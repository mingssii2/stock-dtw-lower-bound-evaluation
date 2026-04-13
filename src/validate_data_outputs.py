"""Validate v1 data output CSVs against schemas and invariants."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import numpy as np
import pandas as pd


TEMPLATE_BY_OUTPUT = {
    "prices_raw_v1.csv": "prices_raw_template.csv",
    "prices_features_v1.csv": "prices_features_template.csv",
    "windows_v1.csv": "windows_template.csv",
    "data_manifest_v1.csv": "data_manifest_template.csv",
    "window_manifest_v1.csv": "window_manifest_template.csv",
}
SCHEMA_DIR = "schemas"


def read_header(path: Path) -> list[str]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return next(csv.reader(handle))


def validate_schema(root: Path, data_dir: Path) -> None:
    for output_name, template_name in TEMPLATE_BY_OUTPUT.items():
        output_path = data_dir / output_name
        template_path = root / SCHEMA_DIR / template_name
        if not output_path.exists():
            raise FileNotFoundError(f"Missing output file: {output_path}")
        if read_header(output_path) != read_header(template_path):
            raise ValueError(f"Header mismatch for {output_name}")
        print(f"PASS schema: {output_name}")


def validate_windows(windows: pd.DataFrame) -> None:
    expected_representations = {"price_z", "ret_1d"}
    expected_lengths = {20, 40, 60}
    if set(windows["representation"].unique()) != expected_representations:
        raise ValueError("windows_v1.csv must contain exactly price_z and ret_1d representations")
    if set(windows["window_length"].astype(int).unique()) != expected_lengths:
        raise ValueError("windows_v1.csv must contain exactly window lengths 20, 40, and 60")
    if not set(windows["split_role"].unique()).issubset({"candidate", "query"}):
        raise ValueError("split_role must contain only candidate/query values")
    if windows["window_id"].duplicated().any():
        raise ValueError("Duplicate window_id values found")
    if not (windows["end_idx"] - windows["start_idx"] + 1).eq(windows["window_length"]).all():
        raise ValueError("Window index spans do not match window_length")
    if not windows["n_points"].eq(windows["window_length"]).all():
        raise ValueError("n_points values do not match window_length")

    bad_json: list[str] = []
    bad_price_z: list[tuple[str, float, float]] = []
    for row in windows.itertuples(index=False):
        values = json.loads(row.series_json)
        if len(values) != int(row.n_points):
            bad_json.append(row.window_id)
            continue
        if row.representation == "price_z":
            arr = np.asarray(values, dtype=float)
            mean = float(arr.mean())
            std = float(arr.std(ddof=0))
            if abs(mean) > 1e-8 or abs(std - 1.0) > 1e-8:
                bad_price_z.append((row.window_id, mean, std))

    if bad_json:
        raise ValueError(f"series_json length mismatch examples: {bad_json[:5]}")
    if bad_price_z:
        raise ValueError(f"price_z normalization failures: {bad_price_z[:5]}")

    print(
        f"PASS windows: {len(windows)} rows, all series_json lengths valid, "
        "all price_z windows normalized"
    )


def validate_manifests(
    raw: pd.DataFrame,
    features: pd.DataFrame,
    windows: pd.DataFrame,
    data_manifest: pd.DataFrame,
    window_manifest: pd.DataFrame,
) -> None:
    for row in data_manifest.itertuples(index=False):
        ticker = row.ticker
        raw_count = int((raw["ticker"] == ticker).sum())
        valid_count = int(((features["ticker"] == ticker) & features["is_valid_row"].astype(bool)).sum())
        ticker_windows = windows[windows["ticker"] == ticker]
        price_z_count = int((ticker_windows["representation"] == "price_z").sum())
        ret_1d_count = int((ticker_windows["representation"] == "ret_1d").sum())

        if int(row.n_rows_raw) != raw_count:
            raise ValueError(f"data_manifest raw count mismatch for {ticker}")
        if int(row.n_rows_valid) != valid_count:
            raise ValueError(f"data_manifest valid count mismatch for {ticker}")
        if int(row.n_windows_price_z) != price_z_count:
            raise ValueError(f"data_manifest price_z count mismatch for {ticker}")
        if int(row.n_windows_ret_1d) != ret_1d_count:
            raise ValueError(f"data_manifest ret_1d count mismatch for {ticker}")
    print("PASS data_manifest consistency")

    for row in window_manifest.itertuples(index=False):
        subset = windows[
            (windows["representation"] == row.representation)
            & (windows["window_length"].astype(int) == int(row.window_length))
        ]
        query_count = int((subset["split_role"] == "query").sum())
        candidate_count = int((subset["split_role"] == "candidate").sum())
        if int(row.n_query_windows) != query_count:
            raise ValueError(f"window_manifest query count mismatch for {row.representation} L{row.window_length}")
        if int(row.n_candidate_windows) != candidate_count:
            raise ValueError(
                f"window_manifest candidate count mismatch for {row.representation} L{row.window_length}"
            )
        if int(row.n_total_windows) != len(subset):
            raise ValueError(f"window_manifest total count mismatch for {row.representation} L{row.window_length}")
    print("PASS window_manifest consistency")


def validate_locked_outputs(raw: pd.DataFrame, data_manifest: pd.DataFrame) -> None:
    if set(raw["source"].unique()) != {"yfinance"}:
        raise ValueError("prices_raw_v1.csv source must be yfinance")
    if raw["adj_close"].isna().any():
        raise ValueError("prices_raw_v1.csv adj_close contains missing values")
    if not data_manifest["status"].eq("ok").all():
        raise ValueError("Not all rows in data_manifest_v1.csv have status ok")
    print("PASS locked output checks: source=yfinance, adj_close present, all manifest statuses ok")


def run_validation(root: Path, data_dir: Path) -> None:
    validate_schema(root, data_dir)

    raw = pd.read_csv(data_dir / "prices_raw_v1.csv")
    features = pd.read_csv(data_dir / "prices_features_v1.csv")
    windows = pd.read_csv(data_dir / "windows_v1.csv")
    data_manifest = pd.read_csv(data_dir / "data_manifest_v1.csv")
    window_manifest = pd.read_csv(data_dir / "window_manifest_v1.csv")

    validate_windows(windows)
    validate_manifests(raw, features, windows, data_manifest, window_manifest)
    validate_locked_outputs(raw, data_manifest)

    print("\nSUMMARY")
    for name, frame in [
        ("prices_raw_v1.csv", raw),
        ("prices_features_v1.csv", features),
        ("windows_v1.csv", windows),
        ("data_manifest_v1.csv", data_manifest),
        ("window_manifest_v1.csv", window_manifest),
    ]:
        print(f"{name}: rows={len(frame)}, cols={len(frame.columns)}")


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Validate v1 data output CSVs.")
    parser.add_argument(
        "--data-dir",
        default="data",
        help="Directory containing v1 data output CSVs. Relative paths are resolved from the repository root.",
    )
    return parser


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    args = build_arg_parser().parse_args()
    data_dir = Path(args.data_dir)
    if not data_dir.is_absolute():
        data_dir = root / data_dir
    run_validation(root=root, data_dir=data_dir)


if __name__ == "__main__":
    main()
