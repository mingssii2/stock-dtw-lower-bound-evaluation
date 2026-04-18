"""Build the consolidated extension method comparison CSV.

The main pipeline writes ``outputs/method_summary_v1.csv`` and the paper-
inspired extension scripts write ``outputs/extensions/lb_new_summary_v1.csv``
and ``outputs/extensions/lb_keogh_ea_summary_v1.csv``. Analysis downstream
needs all three joined in one table. This script assembles them into
``outputs/extensions/extension_method_comparison_v1.csv`` without changing any
numbers, tagging each row with the source family (``main_v1`` vs
``paper_extension``).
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


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Consolidate main + paper-extension summaries into one CSV."
    )
    parser.add_argument(
        "--method-summary",
        default="outputs/method_summary_v1.csv",
        help="Path to method_summary_v1.csv from the main evaluation pipeline.",
    )
    parser.add_argument(
        "--lb-new-summary",
        default="outputs/extensions/lb_new_summary_v1.csv",
    )
    parser.add_argument(
        "--lb-keogh-ea-summary",
        default="outputs/extensions/lb_keogh_ea_summary_v1.csv",
    )
    parser.add_argument(
        "--output",
        default="outputs/extensions/extension_method_comparison_v1.csv",
    )
    return parser.parse_args()


def _select(df: pd.DataFrame, family: str) -> pd.DataFrame:
    result = pd.DataFrame(index=df.index, columns=OUTPUT_COLUMNS)
    result["method"] = df["method"]
    result["extension_family"] = family
    result["representation"] = df["representation"]
    result["window_length"] = df["window_length"].astype(int)
    result["n_queries"] = df["n_queries"].astype(int)
    result["avg_runtime_ms"] = df["avg_runtime_ms"]
    result["avg_pruning_rate"] = df["avg_pruning_rate"]
    result["avg_top1_agreement"] = df["avg_top1_agreement"]
    result["avg_topk_overlap"] = df["avg_topk_overlap"]
    if "avg_lb_tightness" in df.columns:
        result["avg_lb_tightness"] = df["avg_lb_tightness"]
    if "avg_lb_runtime_ms" in df.columns:
        result["avg_lb_runtime_ms"] = df["avg_lb_runtime_ms"]
    if "avg_lb_point_fraction_evaluated" in df.columns:
        result["avg_lb_point_fraction_evaluated"] = df["avg_lb_point_fraction_evaluated"]
    return result


def main() -> None:
    args = parse_args()
    root = Path(__file__).resolve().parents[1]

    method_path = (root / args.method_summary).resolve()
    lb_new_path = (root / args.lb_new_summary).resolve()
    lb_keogh_ea_path = (root / args.lb_keogh_ea_summary).resolve()
    output_path = (root / args.output).resolve()

    for path in (method_path, lb_new_path, lb_keogh_ea_path):
        if not path.exists():
            raise FileNotFoundError(
                f"Missing input: {path}. Run the main and extension pipelines first."
            )

    main_df = pd.read_csv(method_path)
    lb_new_df = pd.read_csv(lb_new_path)
    lb_keogh_ea_df = pd.read_csv(lb_keogh_ea_path)

    main_order = ["price_z", "ret_1d"]
    main_df["_rep_order"] = main_df["representation"].map({v: i for i, v in enumerate(main_order)})
    main_df["_method_order"] = main_df["method"].map({"full_dtw": 0, "lb_kim": 1, "lb_keogh": 2})
    main_df = main_df.sort_values(["_rep_order", "window_length", "_method_order"]).drop(
        columns=["_rep_order", "_method_order"]
    )

    combined = pd.concat(
        [
            _select(main_df, "main_v1"),
            _select(lb_new_df, "paper_extension"),
            _select(lb_keogh_ea_df, "paper_extension"),
        ],
        ignore_index=True,
    )
    combined = combined.loc[:, OUTPUT_COLUMNS]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(output_path, index=False)
    print(f"Wrote {output_path} ({len(combined)} rows)")


if __name__ == "__main__":
    main()
