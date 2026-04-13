"""Build analysis-only runtime tradeoff summaries.

This script does not change the locked v1 evaluation schemas. It reads the
query-level output produced by ``src/evaluation_pipeline.py`` and writes two
derived CSVs under ``outputs/analysis/``:

- runtime_tradeoff_summary_v1.csv
- query_runtime_winner_counts_v1.csv

The goal is to make the final analysis clearer by separating "prunes many DTW
computations" from "fastest wall-clock method overall".
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd


MAIN_METHODS = ["full_dtw", "lb_kim", "lb_keogh"]
LOWER_BOUND_METHODS = ["lb_kim", "lb_keogh"]

REQUIRED_QUERY_COLUMNS = [
    "query_window_id",
    "representation",
    "window_length",
    "method",
    "runtime_ms",
    "n_candidates_total",
    "n_candidates_pruned",
    "n_candidates_evaluated",
    "pruning_rate",
    "top1_same_as_full_dtw",
    "topk_overlap_with_full_dtw",
    "lb_runtime_ms",
    "dtw_runtime_after_pruning_ms",
    "lb_tightness_mean",
]

RUNTIME_TRADEOFF_COLUMNS = [
    "representation",
    "window_length",
    "n_queries",
    "fastest_method_by_mean",
    "fastest_mean_runtime_ms",
    "fastest_method_by_median",
    "fastest_median_runtime_ms",
    "full_dtw_mean_runtime_ms",
    "full_dtw_median_runtime_ms",
    "best_lower_bound_method_by_mean",
    "best_lower_bound_mean_runtime_ms",
    "best_lower_bound_median_runtime_ms",
    "best_lower_bound_pruning_rate",
    "best_lower_bound_tightness",
    "best_pruning_lower_bound_method",
    "best_pruning_rate",
    "best_pruning_method_mean_runtime_ms",
    "speedup_fastest_mean_vs_full_dtw",
    "speedup_best_lb_mean_vs_full_dtw",
    "runtime_interpretation",
]

QUERY_WINNER_COLUMNS = [
    "representation",
    "window_length",
    "method",
    "n_queries",
    "n_query_wins",
    "win_rate",
    "median_winning_margin_ms",
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create analysis-only runtime tradeoff outputs."
    )
    parser.add_argument(
        "--query-results",
        default="outputs/query_results_v1.csv",
        help="Path to query_results_v1.csv from the main evaluation pipeline.",
    )
    parser.add_argument(
        "--output-dir",
        default="outputs/analysis",
        help="Directory for derived analysis CSV outputs.",
    )
    return parser.parse_args()


def require_columns(df: pd.DataFrame, required: Iterable[str], path: Path) -> None:
    missing = [column for column in required if column not in df.columns]
    if missing:
        raise ValueError(f"{path} is missing required columns: {missing}")


def validate_query_results(df: pd.DataFrame, path: Path) -> None:
    require_columns(df, REQUIRED_QUERY_COLUMNS, path)

    methods = set(df["method"].dropna().unique())
    expected = set(MAIN_METHODS)
    if methods != expected:
        raise ValueError(
            f"{path} must contain exactly methods {MAIN_METHODS}, found {sorted(methods)}"
        )

    if (df["runtime_ms"] < 0).any():
        raise ValueError("runtime_ms must be non-negative")
    if ((df["pruning_rate"] < 0) | (df["pruning_rate"] > 1)).any():
        raise ValueError("pruning_rate must be in [0, 1]")
    if ((df["topk_overlap_with_full_dtw"] < 0) | (df["topk_overlap_with_full_dtw"] > 1)).any():
        raise ValueError("topk_overlap_with_full_dtw must be in [0, 1]")
    if not set(df["top1_same_as_full_dtw"].dropna().unique()).issubset({0, 1}):
        raise ValueError("top1_same_as_full_dtw must contain only 0 or 1")

    lb_rows = df["method"].isin(LOWER_BOUND_METHODS)
    if (
        df.loc[lb_rows, "n_candidates_total"]
        != df.loc[lb_rows, "n_candidates_pruned"]
        + df.loc[lb_rows, "n_candidates_evaluated"]
    ).any():
        raise ValueError(
            "lower-bound rows must satisfy total = pruned + evaluated candidates"
        )

    full_rows = df["method"] == "full_dtw"
    if (df.loc[full_rows, "n_candidates_pruned"] != 0).any():
        raise ValueError("full_dtw rows must have n_candidates_pruned = 0")
    if (df.loc[full_rows, "pruning_rate"] != 0).any():
        raise ValueError("full_dtw rows must have pruning_rate = 0")

    duplicates = df.duplicated(
        subset=["representation", "window_length", "query_window_id", "method"]
    )
    if duplicates.any():
        raise ValueError("duplicate query/method rows found in query results")

    counts = (
        df.groupby(["representation", "window_length", "query_window_id"])["method"]
        .nunique()
        .reset_index(name="n_methods")
    )
    bad_counts = counts[counts["n_methods"] != len(MAIN_METHODS)]
    if not bad_counts.empty:
        raise ValueError(
            "each query must have exactly one row for full_dtw, lb_kim, and lb_keogh"
        )


def build_method_stats(df: pd.DataFrame) -> pd.DataFrame:
    grouped = df.groupby(["representation", "window_length", "method"], as_index=False)
    stats = grouped.agg(
        n_queries=("query_window_id", "nunique"),
        mean_runtime_ms=("runtime_ms", "mean"),
        median_runtime_ms=("runtime_ms", "median"),
        p90_runtime_ms=("runtime_ms", lambda values: float(np.percentile(values, 90))),
        avg_pruning_rate=("pruning_rate", "mean"),
        avg_lb_runtime_ms=("lb_runtime_ms", "mean"),
        avg_dtw_runtime_after_pruning_ms=("dtw_runtime_after_pruning_ms", "mean"),
        avg_lb_tightness=("lb_tightness_mean", "mean"),
    )
    return stats


def _speedup(baseline_runtime: float, method_runtime: float) -> float:
    if method_runtime <= 0:
        return np.nan
    return baseline_runtime / method_runtime


def _runtime_interpretation(fastest_mean: str, fastest_median: str) -> str:
    if fastest_mean == fastest_median == "full_dtw":
        return "full_dtw_fastest; lower_bounds_prune_but_overhead_dominates"
    if fastest_mean == fastest_median:
        return "lower_bound_fastest; pruning_translates_to_wall_clock_gain"
    return (
        f"mean_fastest={fastest_mean};median_fastest={fastest_median};"
        "check_outlier_or_cold_start_sensitivity"
    )


def build_runtime_tradeoff_summary(stats: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []

    for (representation, window_length), group in stats.groupby(
        ["representation", "window_length"], sort=True
    ):
        by_mean = group.sort_values(["mean_runtime_ms", "method"]).reset_index(drop=True)
        by_median = group.sort_values(["median_runtime_ms", "method"]).reset_index(drop=True)
        fastest_mean = by_mean.iloc[0]
        fastest_median = by_median.iloc[0]

        full = group[group["method"] == "full_dtw"].iloc[0]
        lb_group = group[group["method"].isin(LOWER_BOUND_METHODS)].copy()
        best_lb = lb_group.sort_values(["mean_runtime_ms", "method"]).iloc[0]
        best_pruning = lb_group.sort_values(
            ["avg_pruning_rate", "mean_runtime_ms", "method"],
            ascending=[False, True, True],
        ).iloc[0]

        full_mean = float(full["mean_runtime_ms"])
        fastest_mean_runtime = float(fastest_mean["mean_runtime_ms"])
        best_lb_mean_runtime = float(best_lb["mean_runtime_ms"])

        rows.append(
            {
                "representation": representation,
                "window_length": int(window_length),
                "n_queries": int(full["n_queries"]),
                "fastest_method_by_mean": str(fastest_mean["method"]),
                "fastest_mean_runtime_ms": fastest_mean_runtime,
                "fastest_method_by_median": str(fastest_median["method"]),
                "fastest_median_runtime_ms": float(fastest_median["median_runtime_ms"]),
                "full_dtw_mean_runtime_ms": full_mean,
                "full_dtw_median_runtime_ms": float(full["median_runtime_ms"]),
                "best_lower_bound_method_by_mean": str(best_lb["method"]),
                "best_lower_bound_mean_runtime_ms": best_lb_mean_runtime,
                "best_lower_bound_median_runtime_ms": float(best_lb["median_runtime_ms"]),
                "best_lower_bound_pruning_rate": float(best_lb["avg_pruning_rate"]),
                "best_lower_bound_tightness": float(best_lb["avg_lb_tightness"]),
                "best_pruning_lower_bound_method": str(best_pruning["method"]),
                "best_pruning_rate": float(best_pruning["avg_pruning_rate"]),
                "best_pruning_method_mean_runtime_ms": float(best_pruning["mean_runtime_ms"]),
                "speedup_fastest_mean_vs_full_dtw": _speedup(
                    full_mean, fastest_mean_runtime
                ),
                "speedup_best_lb_mean_vs_full_dtw": _speedup(
                    full_mean, best_lb_mean_runtime
                ),
                "runtime_interpretation": _runtime_interpretation(
                    str(fastest_mean["method"]), str(fastest_median["method"])
                ),
            }
        )

    return pd.DataFrame(rows, columns=RUNTIME_TRADEOFF_COLUMNS)


def build_query_winner_counts(df: pd.DataFrame) -> pd.DataFrame:
    winner_rows: list[dict[str, object]] = []

    for (representation, window_length, query_window_id), group in df.groupby(
        ["representation", "window_length", "query_window_id"], sort=True
    ):
        ordered = group.sort_values(["runtime_ms", "method"]).reset_index(drop=True)
        winner = ordered.iloc[0]
        margin = (
            float(ordered.iloc[1]["runtime_ms"] - ordered.iloc[0]["runtime_ms"])
            if len(ordered) > 1
            else np.nan
        )
        winner_rows.append(
            {
                "representation": representation,
                "window_length": int(window_length),
                "method": str(winner["method"]),
                "winning_margin_ms": margin,
            }
        )

    winners = pd.DataFrame(winner_rows)
    rows: list[dict[str, object]] = []

    for (representation, window_length), group in winners.groupby(
        ["representation", "window_length"], sort=True
    ):
        n_queries = int(len(group))
        for method in MAIN_METHODS:
            method_wins = group[group["method"] == method]
            rows.append(
                {
                    "representation": representation,
                    "window_length": int(window_length),
                    "method": method,
                    "n_queries": n_queries,
                    "n_query_wins": int(len(method_wins)),
                    "win_rate": len(method_wins) / n_queries if n_queries else np.nan,
                    "median_winning_margin_ms": (
                        float(method_wins["winning_margin_ms"].median())
                        if not method_wins.empty
                        else np.nan
                    ),
                }
            )

    return pd.DataFrame(rows, columns=QUERY_WINNER_COLUMNS)


def write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, float_format="%.10g")


def main() -> None:
    args = parse_args()
    query_results_path = Path(args.query_results)
    output_dir = Path(args.output_dir)

    if not query_results_path.exists():
        raise FileNotFoundError(
            f"{query_results_path} does not exist. Run src/evaluation_pipeline.py first."
        )

    query_results = pd.read_csv(query_results_path)
    validate_query_results(query_results, query_results_path)

    method_stats = build_method_stats(query_results)
    runtime_tradeoff = build_runtime_tradeoff_summary(method_stats)
    winner_counts = build_query_winner_counts(query_results)

    runtime_tradeoff_path = output_dir / "runtime_tradeoff_summary_v1.csv"
    winner_counts_path = output_dir / "query_runtime_winner_counts_v1.csv"
    write_csv(runtime_tradeoff, runtime_tradeoff_path)
    write_csv(winner_counts, winner_counts_path)

    print(f"Wrote {runtime_tradeoff_path} ({len(runtime_tradeoff)} rows)")
    print(f"Wrote {winner_counts_path} ({len(winner_counts)} rows)")


if __name__ == "__main__":
    main()
