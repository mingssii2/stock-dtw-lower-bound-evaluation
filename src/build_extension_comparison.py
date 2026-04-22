"""Build a fair extension comparison CSV on a matched query subset.

The main v1 pipeline evaluates all available queries, while the appendix
extension experiments intentionally run on a smaller subset for practicality.
Directly comparing their pre-aggregated summaries is therefore misleading.

This script aligns the main results to the exact query subset shared by the
extension runs, then recomputes summary rows for all methods on that matched
subset. The output schema stays the same as before.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd


OUTPUT_COLUMNS = [
    "method",
    "extension_family",
    "representation",
    "window_length",
    "n_queries",
    "avg_runtime_ms",
    "avg_pruning_rate",
    "avg_top1_agreement",
    "avg_topk_overlap",
    "avg_lb_tightness",
    "avg_lb_runtime_ms",
    "avg_lb_point_fraction_evaluated",
]

KEY_COLUMNS = ["representation", "window_length", "query_window_id"]
METHOD_ORDER = {"full_dtw": 0, "lb_kim": 1, "lb_keogh": 2, "lb_new": 3, "lb_keogh_ea": 4}
REPRESENTATION_ORDER = {"price_z": 0, "ret_1d": 1}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Rebuild the extension comparison CSV on a matched query subset."
    )
    parser.add_argument(
        "--main-query-results",
        default="outputs/query_results_v1.csv",
        help="Path to the main query-level results from the locked v1 evaluation.",
    )
    parser.add_argument(
        "--lb-new-query-results",
        default="outputs/extensions/lb_new_query_results_v1.csv",
        help="Path to the LB_New appendix query-level results.",
    )
    parser.add_argument(
        "--lb-keogh-ea-query-results",
        default="outputs/extensions/lb_keogh_ea_query_results_v1.csv",
        help="Path to the LB_Keogh EA appendix query-level results.",
    )
    parser.add_argument(
        "--output",
        default="outputs/extensions/extension_method_comparison_v1.csv",
        help="Destination CSV path.",
    )
    return parser.parse_args()


def _resolve(root: Path, path_str: str) -> Path:
    path = Path(path_str)
    return path if path.is_absolute() else (root / path).resolve()


def _load_query_results(path: Path, label: str) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Missing {label}: {path}")
    df = pd.read_csv(path)
    missing = [column for column in KEY_COLUMNS + ["method", "runtime_ms"] if column not in df.columns]
    if missing:
        raise ValueError(f"{label} is missing required columns: {missing}")
    return df


def _matched_query_keys(*frames: pd.DataFrame) -> pd.DataFrame:
    matched = frames[0].loc[:, KEY_COLUMNS].drop_duplicates()
    for frame in frames[1:]:
        matched = matched.merge(
            frame.loc[:, KEY_COLUMNS].drop_duplicates(),
            on=KEY_COLUMNS,
            how="inner",
            validate="one_to_one",
        )
    if matched.empty:
        raise ValueError("No shared query subset found across extension result files.")
    return matched


def _filter_to_keys(df: pd.DataFrame, matched_keys: pd.DataFrame) -> pd.DataFrame:
    filtered = df.merge(matched_keys, on=KEY_COLUMNS, how="inner")
    if filtered.empty:
        raise ValueError("Matched query subset filtering produced zero rows.")
    return filtered


def _mean_or_nan(group: pd.DataFrame, column: str) -> float:
    if column not in group.columns:
        return float("nan")
    series = group[column]
    return float(series.mean()) if series.notna().any() else float("nan")


def _summarize(df: pd.DataFrame, family: str) -> pd.DataFrame:
    records: list[dict[str, float | int | str]] = []
    for (method, representation, window_length), group in df.groupby(
        ["method", "representation", "window_length"],
        sort=False,
    ):
        records.append(
            {
                "method": method,
                "extension_family": family,
                "representation": representation,
                "window_length": int(window_length),
                "n_queries": int(len(group)),
                "avg_runtime_ms": float(group["runtime_ms"].mean()),
                "avg_pruning_rate": float(group["pruning_rate"].mean()),
                "avg_top1_agreement": float(group["top1_same_as_full_dtw"].mean()),
                "avg_topk_overlap": float(group["topk_overlap_with_full_dtw"].mean()),
                "avg_lb_tightness": _mean_or_nan(group, "lb_tightness_mean"),
                "avg_lb_runtime_ms": _mean_or_nan(group, "lb_runtime_ms"),
                "avg_lb_point_fraction_evaluated": _mean_or_nan(group, "lb_point_fraction_evaluated"),
            }
        )

    summary = pd.DataFrame.from_records(records)
    summary["_rep_order"] = summary["representation"].map(REPRESENTATION_ORDER).fillna(999)
    summary["_method_order"] = summary["method"].map(METHOD_ORDER).fillna(999)
    summary = summary.sort_values(
        ["_rep_order", "window_length", "_method_order"],
        kind="mergesort",
    ).drop(columns=["_rep_order", "_method_order"])
    return summary.loc[:, OUTPUT_COLUMNS]


def _validate_counts(df: pd.DataFrame, matched_keys: pd.DataFrame, label: str) -> None:
    expected = matched_keys.groupby(["representation", "window_length"]).size()
    observed = (
        df.loc[:, KEY_COLUMNS]
        .drop_duplicates()
        .groupby(["representation", "window_length"])
        .size()
        .reindex(expected.index)
    )
    if not observed.equals(expected):
        raise ValueError(
            f"{label} does not cover the same matched query subset.\n"
            f"Expected:\n{expected}\nObserved:\n{observed}"
        )


def main() -> None:
    args = parse_args()
    root = Path(__file__).resolve().parents[1]

    main_path = _resolve(root, args.main_query_results)
    lb_new_path = _resolve(root, args.lb_new_query_results)
    lb_keogh_ea_path = _resolve(root, args.lb_keogh_ea_query_results)
    output_path = _resolve(root, args.output)

    main_df = _load_query_results(main_path, "main query results")
    lb_new_df = _load_query_results(lb_new_path, "LB_New query results")
    lb_keogh_ea_df = _load_query_results(lb_keogh_ea_path, "LB_Keogh EA query results")

    matched_keys = _matched_query_keys(lb_new_df, lb_keogh_ea_df)
    main_matched = _filter_to_keys(main_df, matched_keys)
    lb_new_matched = _filter_to_keys(lb_new_df, matched_keys)
    lb_keogh_ea_matched = _filter_to_keys(lb_keogh_ea_df, matched_keys)

    _validate_counts(main_matched[main_matched["method"] == "full_dtw"], matched_keys, "main full_dtw rows")
    _validate_counts(lb_new_matched, matched_keys, "LB_New rows")
    _validate_counts(lb_keogh_ea_matched, matched_keys, "LB_Keogh EA rows")

    combined = pd.concat(
        [
            _summarize(main_matched, "main_v1"),
            _summarize(lb_new_matched, "paper_extension"),
            _summarize(lb_keogh_ea_matched, "paper_extension"),
        ],
        ignore_index=True,
    ).loc[:, OUTPUT_COLUMNS]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(output_path, index=False)

    matched_query_count = matched_keys.groupby(["representation", "window_length"]).size().iloc[0]
    print(
        f"Wrote {output_path} ({len(combined)} rows) using a matched subset of "
        f"{matched_query_count} queries per representation/window-length group."
    )


if __name__ == "__main__":
    main()
