"""Data preparation pipeline for the stock time-series similarity project.

This script downloads Yahoo Finance data, creates feature and rolling-window
tables, writes data manifests, and validates every CSV header against the
locked template files in the repository schemas directory.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd
import yaml


DEFAULT_TICKERS = [
    "AAPL",
    "MSFT",
    "GOOGL",
    "AMZN",
    "META",
    "JPM",
    "JNJ",
    "XOM",
    "PG",
    "NVDA",
]

SCHEMA_DIR = "schemas"
RAW_TEMPLATE = "prices_raw_template.csv"
FEATURES_TEMPLATE = "prices_features_template.csv"
WINDOWS_TEMPLATE = "windows_template.csv"
DATA_MANIFEST_TEMPLATE = "data_manifest_template.csv"
WINDOW_MANIFEST_TEMPLATE = "window_manifest_template.csv"

OUTPUT_FILES = {
    "raw": "prices_raw_v1.csv",
    "features": "prices_features_v1.csv",
    "windows": "windows_v1.csv",
    "data_manifest": "data_manifest_v1.csv",
    "window_manifest": "window_manifest_v1.csv",
}

RAW_REQUIRED = [
    "ticker",
    "market",
    "date",
    "open",
    "high",
    "low",
    "close",
    "adj_close",
    "volume",
    "source",
    "download_timestamp_utc",
    "currency",
]
FEATURE_REQUIRED = [
    "ticker",
    "market",
    "date",
    "adj_close",
    "ret_1d",
    "log_ret_1d",
    "is_valid_row",
]
WINDOW_REQUIRED = [
    "window_id",
    "ticker",
    "market",
    "representation",
    "window_length",
    "start_date",
    "end_date",
    "start_idx",
    "end_idx",
    "split_role",
    "series_json",
    "n_points",
    "volatility_20d",
    "trend_strength",
]


@dataclass(frozen=True)
class TickerSpec:
    symbol: str
    market: str
    currency: str


@dataclass(frozen=True)
class PipelineConfig:
    source: str
    auto_adjust: bool
    interval: str
    lookback_years: int
    min_history_days: int
    primary_representation: str
    secondary_representation: str
    window_lengths: list[int]
    split: dict[str, Any]
    ticker_universe: list[TickerSpec]


def utc_timestamp() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def load_template_columns(root: Path, template_name: str) -> list[str]:
    template_path = root / SCHEMA_DIR / template_name
    with template_path.open("r", newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        try:
            return next(reader)
        except StopIteration as exc:
            raise ValueError(f"Template is empty: {template_path}") from exc


def validate_columns(df: pd.DataFrame, required_columns: Iterable[str], context: str) -> None:
    missing = [column for column in required_columns if column not in df.columns]
    if missing:
        raise ValueError(f"{context} is missing required columns: {missing}")


def enforce_template_schema(df: pd.DataFrame, template_columns: list[str], context: str) -> pd.DataFrame:
    validate_columns(df, template_columns, context)
    extra = [column for column in df.columns if column not in template_columns]
    if extra:
        raise ValueError(f"{context} has columns outside the template schema: {extra}")
    return df.loc[:, template_columns]


def validate_written_schema(output_path: Path, template_columns: list[str]) -> None:
    with output_path.open("r", newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        try:
            output_columns = next(reader)
        except StopIteration as exc:
            raise ValueError(f"Output CSV is empty: {output_path}") from exc
    if output_columns != template_columns:
        raise ValueError(
            f"Schema mismatch for {output_path.name}: expected {template_columns}, got {output_columns}"
        )


def load_config(config_path: Path) -> PipelineConfig:
    with config_path.open("r", encoding="utf-8") as handle:
        raw_config = yaml.safe_load(handle) or {}

    data_config = raw_config.get("data", {})
    scope_config = raw_config.get("scope", {})
    window_config = raw_config.get("windows", {})
    ticker_universe = parse_ticker_universe(data_config.get("ticker_universe"))

    config = PipelineConfig(
        source=data_config.get("source"),
        auto_adjust=bool(data_config.get("auto_adjust")),
        interval=data_config.get("interval"),
        lookback_years=int(data_config.get("lookback_years")),
        min_history_days=int(data_config.get("min_history_days")),
        primary_representation=scope_config.get("primary_representation"),
        secondary_representation=scope_config.get("secondary_representation"),
        window_lengths=[int(length) for length in window_config.get("lengths", [])],
        split=window_config.get("split", {}) or {},
        ticker_universe=ticker_universe,
    )

    if config.source != "yfinance":
        raise ValueError(f"The v1 data pipeline requires data.source='yfinance', got {config.source!r}")
    if config.auto_adjust is not False:
        raise ValueError("The v1 data pipeline requires yfinance auto_adjust=False")
    if config.interval != "1d":
        raise ValueError(f"The v1 data pipeline requires daily interval '1d', got {config.interval!r}")
    if config.primary_representation != "price_z":
        raise ValueError("Locked primary representation must be 'price_z'")
    if config.secondary_representation != "ret_1d":
        raise ValueError("Locked secondary representation must be 'ret_1d'")
    if config.window_lengths != [20, 40, 60]:
        raise ValueError(f"Locked rolling window lengths must be [20, 40, 60], got {config.window_lengths}")

    return config


def normalize_symbol(value: Any) -> str:
    return str(value).upper().strip()


def parse_ticker_universe(raw_universe: Any) -> list[TickerSpec]:
    if raw_universe is None:
        return [TickerSpec(symbol=ticker, market="US", currency="USD") for ticker in DEFAULT_TICKERS]
    if not isinstance(raw_universe, list):
        raise ValueError("data.ticker_universe must be a list of ticker specs")

    specs: list[TickerSpec] = []
    seen: set[str] = set()
    for item in raw_universe:
        if not isinstance(item, dict):
            raise ValueError("Each data.ticker_universe item must be a mapping")
        symbol = normalize_symbol(item.get("symbol"))
        market = str(item.get("market", "")).upper().strip()
        currency = str(item.get("currency", "")).upper().strip()
        if not symbol or symbol == "NONE":
            raise ValueError("Each data.ticker_universe item requires a non-empty symbol")
        if not market:
            raise ValueError(f"Ticker {symbol} requires a non-empty market")
        if not currency:
            raise ValueError(f"Ticker {symbol} requires a non-empty currency")
        if symbol in seen:
            raise ValueError(f"Duplicate ticker in data.ticker_universe: {symbol}")
        seen.add(symbol)
        specs.append(TickerSpec(symbol=symbol, market=market, currency=currency))

    if not specs:
        raise ValueError("data.ticker_universe must contain at least one ticker")
    return specs


def split_ticker_args(raw_tickers: list[str] | None) -> list[str]:
    if not raw_tickers:
        return DEFAULT_TICKERS

    tickers: list[str] = []
    for value in raw_tickers:
        tickers.extend(part.strip().upper() for part in value.split(",") if part.strip())
    if not tickers:
        raise ValueError("At least one ticker is required")
    return list(dict.fromkeys(tickers))


def resolve_ticker_specs(args: argparse.Namespace, config: PipelineConfig) -> list[TickerSpec]:
    if args.tickers:
        return [
            TickerSpec(symbol=ticker, market=args.market.upper().strip(), currency=args.currency.upper().strip())
            for ticker in split_ticker_args(args.tickers)
        ]
    return config.ticker_universe


def parse_iso_date(value: str | None, field_name: str) -> date | None:
    if value is None:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError(f"{field_name} must use YYYY-MM-DD format, got {value!r}") from exc


def resolve_date_range(start_arg: str | None, end_arg: str | None, lookback_years: int) -> tuple[date, date]:
    end_date = parse_iso_date(end_arg, "--end") or datetime.now(timezone.utc).date()
    start_date = parse_iso_date(start_arg, "--start") or (
        end_date - timedelta(days=math.ceil(365.25 * lookback_years))
    )
    if start_date >= end_date:
        raise ValueError(f"--start must be before --end, got start={start_date} end={end_date}")
    return start_date, end_date


def canonical_column_name(value: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")


def token(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "_", value.strip().upper()).strip("_")


def extract_ticker_frame(downloaded: pd.DataFrame, ticker: str, n_tickers: int) -> pd.DataFrame:
    if downloaded.empty:
        return pd.DataFrame()

    if isinstance(downloaded.columns, pd.MultiIndex):
        level_zero = downloaded.columns.get_level_values(0)
        level_one = downloaded.columns.get_level_values(1)
        if ticker in level_zero:
            return downloaded[ticker].copy()
        if ticker in level_one:
            return downloaded.xs(ticker, axis=1, level=1).copy()
        return pd.DataFrame()

    if n_tickers == 1:
        return downloaded.copy()
    return pd.DataFrame()


def download_prices(
    ticker_specs: list[TickerSpec],
    start_date: date,
    end_date: date,
    interval: str,
    auto_adjust: bool,
) -> pd.DataFrame:
    try:
        import yfinance as yf
    except ImportError as exc:
        raise RuntimeError("yfinance is required. Install dependencies with: pip install -r requirements.txt") from exc

    end_exclusive = end_date + timedelta(days=1)
    tickers = [spec.symbol for spec in ticker_specs]
    spec_by_symbol = {spec.symbol: spec for spec in ticker_specs}
    downloaded = yf.download(
        tickers=tickers,
        start=start_date.isoformat(),
        end=end_exclusive.isoformat(),
        interval=interval,
        auto_adjust=auto_adjust,
        group_by="ticker",
        progress=False,
        threads=True,
    )

    timestamp = utc_timestamp()
    frames: list[pd.DataFrame] = []
    yfinance_required = ["open", "high", "low", "close", "adj_close", "volume"]

    for ticker in tickers:
        spec = spec_by_symbol[ticker]
        ticker_frame = extract_ticker_frame(downloaded, ticker, len(tickers))
        if ticker_frame.empty:
            continue

        ticker_frame = ticker_frame.copy()
        ticker_frame.index.name = "date"
        ticker_frame = ticker_frame.reset_index()
        rename_map = {column: canonical_column_name(column) for column in ticker_frame.columns}
        ticker_frame = ticker_frame.rename(columns=rename_map)
        validate_columns(ticker_frame, ["date", *yfinance_required], f"yfinance data for {ticker}")

        normalized = pd.DataFrame(
            {
                "ticker": ticker,
                "market": spec.market,
                "date": pd.to_datetime(ticker_frame["date"], errors="coerce").dt.strftime("%Y-%m-%d"),
                "open": ticker_frame["open"],
                "high": ticker_frame["high"],
                "low": ticker_frame["low"],
                "close": ticker_frame["close"],
                "adj_close": ticker_frame["adj_close"],
                "volume": ticker_frame["volume"],
                "source": "yfinance",
                "download_timestamp_utc": timestamp,
                "currency": spec.currency,
            }
        )
        frames.append(normalized)

    if not frames:
        raise ValueError("yfinance returned no rows for the requested tickers and date range")

    return pd.concat(frames, ignore_index=True)


def clean_raw_prices(raw: pd.DataFrame, template_columns: list[str]) -> pd.DataFrame:
    validate_columns(raw, RAW_REQUIRED, "raw price table")
    cleaned = raw.copy()

    cleaned["ticker"] = cleaned["ticker"].astype(str).str.upper().str.strip()
    cleaned["market"] = cleaned["market"].astype(str).str.strip()
    cleaned["currency"] = cleaned["currency"].astype(str).str.upper().str.strip()
    cleaned["source"] = cleaned["source"].astype(str).str.strip()
    cleaned["date"] = pd.to_datetime(cleaned["date"], errors="coerce").dt.strftime("%Y-%m-%d")

    numeric_columns = ["open", "high", "low", "close", "adj_close", "volume"]
    for column in numeric_columns:
        cleaned[column] = pd.to_numeric(cleaned[column], errors="coerce")

    cleaned = cleaned.dropna(subset=["ticker", "market", "date"])
    cleaned = cleaned.dropna(subset=numeric_columns)
    cleaned = cleaned.sort_values(["ticker", "date"]).reset_index(drop=True)

    duplicated = cleaned.duplicated(["ticker", "date"], keep=False)
    if duplicated.any():
        examples = cleaned.loc[duplicated, ["ticker", "date"]].head(10).to_dict("records")
        raise ValueError(f"Duplicate ticker/date rows found after cleaning: {examples}")

    return enforce_template_schema(cleaned, template_columns, "cleaned raw price table")


def create_features(raw: pd.DataFrame, template_columns: list[str]) -> pd.DataFrame:
    validate_columns(raw, RAW_REQUIRED, "raw price table")
    features = raw[["ticker", "market", "date", "adj_close"]].copy()
    features["adj_close"] = pd.to_numeric(features["adj_close"], errors="coerce")
    features = features.sort_values(["ticker", "date"]).reset_index(drop=True)

    previous_adj_close = features.groupby("ticker")["adj_close"].shift(1)
    valid_ratio = (
        features["adj_close"].notna()
        & previous_adj_close.notna()
        & (features["adj_close"] > 0)
        & (previous_adj_close > 0)
    )

    features["ret_1d"] = np.where(valid_ratio, (features["adj_close"] / previous_adj_close) - 1.0, np.nan)
    features["log_ret_1d"] = np.where(valid_ratio, np.log(features["adj_close"] / previous_adj_close), np.nan)
    features["is_valid_row"] = (
        features["adj_close"].notna() & np.isfinite(features["adj_close"]) & (features["adj_close"] > 0)
    )

    return enforce_template_schema(features, template_columns, "feature table")


def compact_json_float_array(values: np.ndarray) -> str:
    rounded = [round(float(value), 10) for value in values]
    return json.dumps(rounded, separators=(",", ":"))


def create_window_record(
    ticker: str,
    market: str,
    representation: str,
    window_length: int,
    start_idx: int,
    end_idx: int,
    dates: pd.Series,
    series_values: np.ndarray,
    volatility_20d: float | None,
    trend_strength: float | None,
) -> dict[str, Any]:
    if len(series_values) != window_length:
        raise ValueError(
            f"Window has wrong length for {ticker} {representation}: "
            f"expected {window_length}, got {len(series_values)}"
        )

    window_id = (
        f"{token(ticker)}_{token(market)}_{representation}_L{window_length}_"
        f"{start_idx:05d}_{end_idx:05d}"
    )
    return {
        "window_id": window_id,
        "ticker": ticker,
        "market": market,
        "representation": representation,
        "window_length": window_length,
        "start_date": dates.iloc[0],
        "end_date": dates.iloc[-1],
        "start_idx": int(start_idx),
        "end_idx": int(end_idx),
        "split_role": "candidate",
        "series_json": compact_json_float_array(series_values),
        "n_points": int(len(series_values)),
        "volatility_20d": volatility_20d,
        "trend_strength": trend_strength,
    }


def eligible_tickers(features: pd.DataFrame, requested_tickers: list[str], min_history_days: int) -> list[str]:
    valid_counts = (
        features.loc[features["is_valid_row"].astype(bool)]
        .groupby("ticker")
        .size()
        .reindex(requested_tickers, fill_value=0)
    )
    return [ticker for ticker, count in valid_counts.items() if int(count) >= min_history_days]


def create_windows(
    features: pd.DataFrame,
    requested_tickers: list[str],
    min_history_days: int,
    window_lengths: list[int],
    template_columns: list[str],
) -> pd.DataFrame:
    validate_columns(features, FEATURE_REQUIRED, "feature table")
    ok_tickers = set(eligible_tickers(features, requested_tickers, min_history_days))
    if not ok_tickers:
        raise ValueError(
            f"No requested ticker has at least min_history_days={min_history_days} valid adjusted-close rows"
        )

    records: list[dict[str, Any]] = []
    for ticker in requested_tickers:
        if ticker not in ok_tickers:
            continue

        ticker_features = features.loc[features["ticker"] == ticker].copy()
        ticker_features = ticker_features.sort_values("date").reset_index(drop=True)
        ticker_features["ret_1d"] = pd.to_numeric(ticker_features["ret_1d"], errors="coerce")
        ticker_features["adj_close"] = pd.to_numeric(ticker_features["adj_close"], errors="coerce")
        ticker_features["volatility_20d"] = ticker_features["ret_1d"].rolling(20, min_periods=2).std(ddof=0)

        market = str(ticker_features["market"].iloc[0])
        dates = ticker_features["date"]
        prices = ticker_features["adj_close"].to_numpy(dtype=float)
        returns = ticker_features["ret_1d"].to_numpy(dtype=float)

        for window_length in window_lengths:
            if len(ticker_features) < window_length:
                continue

            for start_idx in range(0, len(ticker_features) - window_length + 1):
                end_idx = start_idx + window_length - 1
                window_dates = dates.iloc[start_idx : end_idx + 1]
                price_slice = prices[start_idx : end_idx + 1]
                ret_slice = returns[start_idx : end_idx + 1]

                price_valid = np.isfinite(price_slice).all() and (price_slice > 0).all()
                trend_strength = None
                if price_valid:
                    trend_strength = float((price_slice[-1] / price_slice[0]) - 1.0)

                volatility_value = ticker_features.loc[end_idx, "volatility_20d"]
                volatility_20d = float(volatility_value) if pd.notna(volatility_value) else None

                if price_valid:
                    std = float(np.std(price_slice, ddof=0))
                    if not np.isfinite(std) or std <= 0:
                        raise ValueError(
                            f"Cannot z-normalize constant or invalid price window: "
                            f"ticker={ticker}, length={window_length}, start_idx={start_idx}"
                        )
                    price_z = (price_slice - float(np.mean(price_slice))) / std
                    records.append(
                        create_window_record(
                            ticker=ticker,
                            market=market,
                            representation="price_z",
                            window_length=window_length,
                            start_idx=start_idx,
                            end_idx=end_idx,
                            dates=window_dates,
                            series_values=price_z,
                            volatility_20d=volatility_20d,
                            trend_strength=trend_strength,
                        )
                    )

                if np.isfinite(ret_slice).all():
                    records.append(
                        create_window_record(
                            ticker=ticker,
                            market=market,
                            representation="ret_1d",
                            window_length=window_length,
                            start_idx=start_idx,
                            end_idx=end_idx,
                            dates=window_dates,
                            series_values=ret_slice,
                            volatility_20d=volatility_20d,
                            trend_strength=trend_strength,
                        )
                    )

    if not records:
        raise ValueError("No valid rolling windows were created")

    windows = pd.DataFrame.from_records(records)
    duplicated = windows["window_id"].duplicated(keep=False)
    if duplicated.any():
        examples = windows.loc[duplicated, "window_id"].head(10).tolist()
        raise ValueError(f"Duplicate window_id values found: {examples}")

    wrong_length = windows["n_points"].astype(int) != windows["window_length"].astype(int)
    if wrong_length.any():
        examples = windows.loc[wrong_length, ["window_id", "window_length", "n_points"]].head(10).to_dict("records")
        raise ValueError(f"Windows with wrong length found: {examples}")

    return enforce_template_schema(windows, template_columns, "window table")


def assign_split_roles(windows: pd.DataFrame, split_config: dict[str, Any]) -> pd.DataFrame:
    result = windows.copy()
    result["split_role"] = "candidate"

    method = split_config.get("method", "tail_fraction")
    if method != "tail_fraction":
        raise ValueError(f"Unsupported window split method {method!r}; v1 supports only 'tail_fraction'")

    query_fraction = float(split_config.get("query_fraction", 0.10))
    min_query = int(split_config.get("min_query_windows_per_group", 1))
    max_query = int(split_config.get("max_query_windows_per_group", 25))

    if not (0 < query_fraction < 1):
        raise ValueError(f"query_fraction must be between 0 and 1, got {query_fraction}")
    if min_query < 0 or max_query < 0:
        raise ValueError("min_query_windows_per_group and max_query_windows_per_group must be non-negative")
    if max_query and min_query > max_query:
        raise ValueError("min_query_windows_per_group cannot exceed max_query_windows_per_group")

    group_columns = ["ticker", "representation", "window_length"]
    for _, group in result.groupby(group_columns, sort=False):
        ordered = group.sort_values(["end_idx", "start_idx"])
        group_size = len(ordered)
        if group_size <= 1 or max_query == 0:
            continue

        n_query = max(min_query, int(math.ceil(group_size * query_fraction)))
        n_query = min(n_query, max_query)
        n_query = min(n_query, group_size - 1)
        if n_query <= 0:
            continue

        query_indexes = ordered.tail(n_query).index
        result.loc[query_indexes, "split_role"] = "query"

    return result


def create_data_manifest(
    raw: pd.DataFrame,
    features: pd.DataFrame,
    windows: pd.DataFrame,
    ticker_specs: list[TickerSpec],
    min_history_days: int,
    template_columns: list[str],
) -> pd.DataFrame:
    records: list[dict[str, Any]] = []
    requested_tickers = [spec.symbol for spec in ticker_specs]
    market_by_ticker = {spec.symbol: spec.market for spec in ticker_specs}
    for ticker in requested_tickers:
        raw_ticker = raw.loc[raw["ticker"] == ticker]
        feature_ticker = features.loc[features["ticker"] == ticker]
        valid_rows = feature_ticker.loc[feature_ticker["is_valid_row"].astype(bool)]
        window_ticker = windows.loc[windows["ticker"] == ticker]

        n_rows_raw = int(len(raw_ticker))
        n_rows_valid = int(len(valid_rows))
        n_windows_price_z = int((window_ticker["representation"] == "price_z").sum()) if not window_ticker.empty else 0
        n_windows_ret_1d = int((window_ticker["representation"] == "ret_1d").sum()) if not window_ticker.empty else 0

        if n_rows_raw == 0:
            status = "no_raw_rows"
            notes = "No rows returned by yfinance for this ticker."
        elif n_rows_valid < min_history_days:
            status = "insufficient_history"
            notes = f"Excluded from windows because n_rows_valid < min_history_days ({min_history_days})."
        elif n_windows_price_z == 0 or n_windows_ret_1d == 0:
            status = "no_windows"
            notes = "No valid windows were created after feature validation."
        else:
            status = "ok"
            notes = ""

        records.append(
            {
                "ticker": ticker,
                "market": market_by_ticker[ticker],
                "min_date": raw_ticker["date"].min() if n_rows_raw else "",
                "max_date": raw_ticker["date"].max() if n_rows_raw else "",
                "n_rows_raw": n_rows_raw,
                "n_rows_valid": n_rows_valid,
                "n_windows_price_z": n_windows_price_z,
                "n_windows_ret_1d": n_windows_ret_1d,
                "status": status,
                "notes": notes,
            }
        )

    manifest = pd.DataFrame.from_records(records)
    return enforce_template_schema(manifest, template_columns, "data manifest")


def create_window_manifest(
    windows: pd.DataFrame,
    representations: list[str],
    window_lengths: list[int],
    created_timestamp: str,
    template_columns: list[str],
) -> pd.DataFrame:
    records: list[dict[str, Any]] = []
    for representation in representations:
        for window_length in window_lengths:
            subset = windows.loc[
                (windows["representation"] == representation)
                & (windows["window_length"].astype(int) == int(window_length))
            ]
            n_query = int((subset["split_role"] == "query").sum())
            n_candidate = int((subset["split_role"] == "candidate").sum())
            records.append(
                {
                    "representation": representation,
                    "window_length": int(window_length),
                    "n_query_windows": n_query,
                    "n_candidate_windows": n_candidate,
                    "n_total_windows": int(len(subset)),
                    "created_timestamp_utc": created_timestamp,
                }
            )

    manifest = pd.DataFrame.from_records(records)
    return enforce_template_schema(manifest, template_columns, "window manifest")


def write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def run_pipeline(args: argparse.Namespace) -> dict[str, Path]:
    root = Path(__file__).resolve().parents[1]
    config_path = (root / args.config).resolve() if not Path(args.config).is_absolute() else Path(args.config)
    output_dir = (root / args.output_dir).resolve() if not Path(args.output_dir).is_absolute() else Path(args.output_dir)

    template_columns = {
        "raw": load_template_columns(root, RAW_TEMPLATE),
        "features": load_template_columns(root, FEATURES_TEMPLATE),
        "windows": load_template_columns(root, WINDOWS_TEMPLATE),
        "data_manifest": load_template_columns(root, DATA_MANIFEST_TEMPLATE),
        "window_manifest": load_template_columns(root, WINDOW_MANIFEST_TEMPLATE),
    }

    config = load_config(config_path)
    ticker_specs = resolve_ticker_specs(args, config)
    tickers = [spec.symbol for spec in ticker_specs]
    start_date, end_date = resolve_date_range(args.start, args.end, config.lookback_years)

    raw = download_prices(
        ticker_specs=ticker_specs,
        start_date=start_date,
        end_date=end_date,
        interval=config.interval,
        auto_adjust=config.auto_adjust,
    )
    raw = clean_raw_prices(raw, template_columns["raw"])

    features = create_features(raw, template_columns["features"])
    windows = create_windows(
        features=features,
        requested_tickers=tickers,
        min_history_days=config.min_history_days,
        window_lengths=config.window_lengths,
        template_columns=template_columns["windows"],
    )
    windows = assign_split_roles(windows, config.split)
    windows = enforce_template_schema(windows, template_columns["windows"], "window table with split roles")

    created_timestamp = utc_timestamp()
    data_manifest = create_data_manifest(
        raw=raw,
        features=features,
        windows=windows,
        ticker_specs=ticker_specs,
        min_history_days=config.min_history_days,
        template_columns=template_columns["data_manifest"],
    )
    window_manifest = create_window_manifest(
        windows=windows,
        representations=[config.primary_representation, config.secondary_representation],
        window_lengths=config.window_lengths,
        created_timestamp=created_timestamp,
        template_columns=template_columns["window_manifest"],
    )

    outputs = {
        "raw": output_dir / OUTPUT_FILES["raw"],
        "features": output_dir / OUTPUT_FILES["features"],
        "windows": output_dir / OUTPUT_FILES["windows"],
        "data_manifest": output_dir / OUTPUT_FILES["data_manifest"],
        "window_manifest": output_dir / OUTPUT_FILES["window_manifest"],
    }

    write_csv(raw, outputs["raw"])
    write_csv(features, outputs["features"])
    write_csv(windows, outputs["windows"])
    write_csv(data_manifest, outputs["data_manifest"])
    write_csv(window_manifest, outputs["window_manifest"])

    for key, output_path in outputs.items():
        validate_written_schema(output_path, template_columns[key])

    return outputs


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the yfinance data pipeline and write v1 CSV files."
    )
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Path to config.yaml. Relative paths are resolved from the repository root.",
    )
    parser.add_argument(
        "--output-dir",
        default="data",
        help="Directory for v1 data output CSVs. Relative paths are resolved from the repository root.",
    )
    parser.add_argument(
        "--tickers",
        nargs="*",
        help=(
            "Ticker symbols to download. Accepts space-separated values or comma-separated groups. "
            "Defaults to data.ticker_universe in config.yaml."
        ),
    )
    parser.add_argument("--market", default="US", help="Market label for --tickers overrides.")
    parser.add_argument("--currency", default="USD", help="Currency label for --tickers overrides.")
    parser.add_argument("--start", help="Start date in YYYY-MM-DD format. Defaults to config lookback_years.")
    parser.add_argument("--end", help="End date in YYYY-MM-DD format. Defaults to today's UTC date.")
    return parser


def main() -> None:
    parser = build_arg_parser()
    args = parser.parse_args()
    outputs = run_pipeline(args)
    print("Data pipeline completed. Outputs written:")
    for label, path in outputs.items():
        print(f"- {label}: {path}")


if __name__ == "__main__":
    main()
