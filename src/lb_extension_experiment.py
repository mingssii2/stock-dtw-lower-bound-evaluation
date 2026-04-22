"""Experimental lower-bound extension for stock-window DTW retrieval.

This script intentionally writes to outputs/extensions instead of the locked v1
output files. It evaluates LB_New, one of the lower bounds discussed in the
PDTW-plugin paper, as an analysis-only extension against the existing full_dtw
baseline logic.
"""

from __future__ import annotations

import argparse
import csv
import math
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from numba import njit

from evaluation_pipeline import (
    EPSILON,
    WINDOWS_TEMPLATE,
    QueryBaseline,
    compute_lb_tightness,
    constrained_dtw_batch,
    constrained_dtw_distance,
    eligible_candidate_mask,
    lb_keogh_cascade_batch,
    lb_kim_batch,
    load_config,
    load_template_columns,
    load_windows,
    materialize_group,
    topk_order,
    validate_windows_against_config,
)
from timing_utils import TIMING_REPEATS, time_median_ms, warm_up_kernels


QUERY_OUTPUT = "lb_new_query_results_v1.csv"
SUMMARY_OUTPUT = "lb_new_summary_v1.csv"
METHOD = "lb_new"

QUERY_COLUMNS = [
    "query_id",
    "query_window_id",
    "query_ticker",
    "query_market",
    "representation",
    "window_length",
    "method",
    "best_match_window_id",
    "best_match_ticker",
    "best_match_market",
    "best_match_distance",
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
    "max_bound_violation",
    "notes",
]

SUMMARY_COLUMNS = [
    "method",
    "representation",
    "window_length",
    "n_queries",
    "avg_runtime_ms",
    "median_runtime_ms",
    "avg_pruning_rate",
    "avg_top1_agreement",
    "avg_topk_overlap",
    "avg_lb_runtime_ms",
    "avg_dtw_runtime_after_pruning_ms",
    "avg_lb_tightness",
    "efficiency_score",
    "max_bound_violation",
    "notes",
]


@njit(cache=True)
def lb_new_one_way(a: np.ndarray, b: np.ndarray, radius: int) -> float:
    """LB_New(a, b) from the paper: row-wise minimum inside b's warping band."""
    n = a.shape[0]
    total = 0.0
    for i in range(n):
        start = i - radius
        if start < 0:
            start = 0
        end = i + radius
        if end >= n:
            end = n - 1

        lo = b[start]
        hi = b[start]
        for j in range(start + 1, end + 1):
            value = b[j]
            if value < lo:
                lo = value
            if value > hi:
                hi = value

        value = a[i]
        if value > hi:
            diff = value - hi
            total += diff * diff
        elif value < lo:
            diff = lo - value
            total += diff * diff
        else:
            best = 1.0e300
            for j in range(start, end + 1):
                diff = value - b[j]
                sq = diff * diff
                if sq < best:
                    best = sq
            total += best
    return math.sqrt(total)


@njit(cache=True)
def lb_new_cascade_batch(query: np.ndarray, candidates: np.ndarray, radius: int) -> np.ndarray:
    """Two-way LB_New cascade using max(LB_New(query,candidate), LB_New(candidate,query))."""
    n_candidates = candidates.shape[0]
    bounds = np.empty(n_candidates, dtype=np.float64)
    for i in range(n_candidates):
        forward = lb_new_one_way(query, candidates[i], radius)
        reverse = lb_new_one_way(candidates[i], query, radius)
        if reverse > forward:
            bounds[i] = reverse
        else:
            bounds[i] = forward
    return bounds


def make_row(
    query_id: int,
    query_row: pd.Series,
    best_row: pd.Series,
    best_distance: float,
    runtime_ms: float,
    n_candidates_total: int,
    n_candidates_pruned: int,
    n_candidates_evaluated: int,
    top1_agreement: int,
    topk_overlap: float,
    lb_runtime_ms: float,
    dtw_runtime_after_pruning_ms: float,
    lb_tightness_mean: float,
    max_bound_violation: float,
    radius: int,
    top_k: int,
) -> dict[str, Any]:
    pruning_rate = n_candidates_pruned / n_candidates_total if n_candidates_total else 0.0
    return {
        "query_id": query_id,
        "query_window_id": query_row["window_id"],
        "query_ticker": query_row["ticker"],
        "query_market": query_row["market"],
        "representation": query_row["representation"],
        "window_length": int(query_row["window_length"]),
        "method": METHOD,
        "best_match_window_id": best_row["window_id"],
        "best_match_ticker": best_row["ticker"],
        "best_match_market": best_row["market"],
        "best_match_distance": best_distance,
        "runtime_ms": runtime_ms,
        "n_candidates_total": n_candidates_total,
        "n_candidates_pruned": n_candidates_pruned,
        "n_candidates_evaluated": n_candidates_evaluated,
        "pruning_rate": pruning_rate,
        "top1_same_as_full_dtw": top1_agreement,
        "topk_overlap_with_full_dtw": topk_overlap,
        "lb_runtime_ms": lb_runtime_ms,
        "dtw_runtime_after_pruning_ms": dtw_runtime_after_pruning_ms,
        "lb_tightness_mean": lb_tightness_mean,
        "max_bound_violation": max_bound_violation,
        "notes": f"experimental=lb_new_two_way;constrained_dtw_radius={radius};top_k={top_k}",
    }


def _run_lb_new_dtw_loop(
    bounds: np.ndarray,
    query_values: np.ndarray,
    eligible_arrays: np.ndarray,
    radius: int,
    top_k: int,
) -> tuple[list[float], list[int], list[int]]:
    order = np.argsort(bounds, kind="mergesort")
    best_distances: list[float] = []
    best_indices: list[int] = []
    evaluated_indices: list[int] = []
    cutoff = float("inf")
    for candidate_pos in order:
        if len(best_distances) >= top_k and bounds[candidate_pos] > cutoff:
            break
        distance = constrained_dtw_distance(query_values, eligible_arrays[candidate_pos], radius, cutoff)
        evaluated_indices.append(int(candidate_pos))
        if not np.isfinite(distance):
            continue
        best_distances.append(float(distance))
        best_indices.append(int(candidate_pos))
        best_order = np.argsort(np.asarray(best_distances), kind="mergesort")
        if len(best_order) > top_k:
            best_order = best_order[:top_k]
        best_distances = [best_distances[i] for i in best_order]
        best_indices = [best_indices[i] for i in best_order]
        if len(best_distances) >= top_k:
            cutoff = best_distances[-1]
    return best_distances, best_indices, evaluated_indices


def evaluate_lb_new(
    query_values: np.ndarray,
    eligible_arrays: np.ndarray,
    eligible_rows: pd.DataFrame,
    baseline: QueryBaseline,
    radius: int,
    top_k: int,
) -> tuple[pd.Series, float, int, int, float, float, float, list[str], float, float]:
    bounds, lb_runtime_ms = time_median_ms(
        lambda: lb_new_cascade_batch(query_values, eligible_arrays, radius)
    )

    max_violation = float(np.max(bounds - baseline.full_distances))
    if max_violation > 1e-8:
        raise ValueError(f"LB_New bound exceeded constrained DTW by {max_violation}")

    (best_distances, best_indices, evaluated_indices), dtw_runtime_ms = time_median_ms(
        lambda: _run_lb_new_dtw_loop(bounds, query_values, eligible_arrays, radius, top_k)
    )
    runtime_ms = lb_runtime_ms + dtw_runtime_ms
    if not best_indices:
        raise ValueError("LB_New evaluated no candidate distances")

    best_candidate_pos = best_indices[0]
    best_row = eligible_rows.iloc[best_candidate_pos]
    best_distance = float(best_distances[0])
    evaluated_count = len(set(evaluated_indices))
    pruned_count = len(eligible_rows) - evaluated_count
    lb_tightness = compute_lb_tightness(bounds, baseline.full_distances)
    topk_ids = [str(eligible_rows.iloc[i]["window_id"]) for i in best_indices[: min(top_k, len(best_indices))]]
    return (
        best_row,
        best_distance,
        pruned_count,
        evaluated_count,
        runtime_ms,
        lb_runtime_ms,
        dtw_runtime_ms,
        topk_ids,
        lb_tightness,
        max(0.0, max_violation),
    )


def evaluate_group(
    group_windows: pd.DataFrame,
    group_arrays: np.ndarray,
    query_limit: int,
    top_k: int,
    radius_frac: float,
    overlap_fraction: float,
    query_id_start: int,
) -> tuple[list[dict[str, Any]], int]:
    queries = group_windows[group_windows["split_role"] == "query"].reset_index(drop=False).rename(columns={"index": "array_pos"})
    candidates = group_windows[group_windows["split_role"] == "candidate"].reset_index(drop=False).rename(columns={"index": "array_pos"})
    queries = queries.head(query_limit)

    results: list[dict[str, Any]] = []
    query_id = query_id_start
    window_length = int(group_windows["window_length"].iloc[0])
    radius = max(1, int(math.ceil(radius_frac * window_length)))
    candidate_array_positions = candidates["array_pos"].to_numpy(dtype=int)
    candidate_arrays = group_arrays[candidate_array_positions]

    for query_tuple in queries.itertuples(index=False):
        query_row = pd.Series(query_tuple._asdict())
        query_values = group_arrays[int(query_row["array_pos"])]
        eligible_mask = eligible_candidate_mask(query_row, candidates, overlap_fraction)
        eligible_rows = candidates.loc[eligible_mask].reset_index(drop=True)
        eligible_arrays = candidate_arrays[eligible_mask]
        n_candidates_total = len(eligible_rows)
        if n_candidates_total == 0:
            raise ValueError(f"Query {query_row['window_id']} has zero eligible candidates")

        full_distances = constrained_dtw_batch(query_values, eligible_arrays, radius)
        full_top_order = topk_order(full_distances, top_k)
        k_eff = min(top_k, n_candidates_total)
        best_pos = int(full_top_order[0])
        best_row = eligible_rows.iloc[best_pos]
        baseline_topk_ids = [str(eligible_rows.iloc[i]["window_id"]) for i in full_top_order]
        baseline = QueryBaseline(
            best_window_id=str(best_row["window_id"]),
            best_ticker=str(best_row["ticker"]),
            best_market=str(best_row["market"]),
            best_distance=float(full_distances[best_pos]),
            topk_ids=baseline_topk_ids,
            full_distances=full_distances,
        )

        (
            lb_best_row,
            lb_best_distance,
            pruned_count,
            evaluated_count,
            runtime_ms,
            lb_runtime_ms,
            dtw_runtime_after_pruning_ms,
            lb_topk_ids,
            lb_tightness,
            max_bound_violation,
        ) = evaluate_lb_new(query_values, eligible_arrays, eligible_rows, baseline, radius, top_k)

        overlap = len(set(lb_topk_ids) & set(baseline.topk_ids)) / k_eff
        top1_agreement = int(str(lb_best_row["window_id"]) == baseline.best_window_id)
        results.append(
            make_row(
                query_id=query_id,
                query_row=query_row,
                best_row=lb_best_row,
                best_distance=lb_best_distance,
                runtime_ms=runtime_ms,
                n_candidates_total=n_candidates_total,
                n_candidates_pruned=pruned_count,
                n_candidates_evaluated=evaluated_count,
                top1_agreement=top1_agreement,
                topk_overlap=overlap,
                lb_runtime_ms=lb_runtime_ms,
                dtw_runtime_after_pruning_ms=dtw_runtime_after_pruning_ms,
                lb_tightness_mean=lb_tightness,
                max_bound_violation=max_bound_violation,
                radius=radius,
                top_k=top_k,
            )
        )
        query_id += 1
    return results, query_id


def summarize(query_results: pd.DataFrame) -> pd.DataFrame:
    records: list[dict[str, Any]] = []
    for keys, group in query_results.groupby(["method", "representation", "window_length"], sort=False):
        method, representation, window_length = keys
        avg_pruning = float(group["pruning_rate"].mean())
        avg_lb_runtime = float(group["lb_runtime_ms"].mean())
        records.append(
            {
                "method": method,
                "representation": representation,
                "window_length": int(window_length),
                "n_queries": int(len(group)),
                "avg_runtime_ms": float(group["runtime_ms"].mean()),
                "median_runtime_ms": float(group["runtime_ms"].median()),
                "avg_pruning_rate": avg_pruning,
                "avg_top1_agreement": float(group["top1_same_as_full_dtw"].mean()),
                "avg_topk_overlap": float(group["topk_overlap_with_full_dtw"].mean()),
                "avg_lb_runtime_ms": avg_lb_runtime,
                "avg_dtw_runtime_after_pruning_ms": float(group["dtw_runtime_after_pruning_ms"].mean()),
                "avg_lb_tightness": float(group["lb_tightness_mean"].mean()),
                "efficiency_score": avg_pruning / max(avg_lb_runtime, EPSILON),
                "max_bound_violation": float(group["max_bound_violation"].max()),
                "notes": "analysis_only_extension;not_part_of_locked_v1_schema",
            }
        )
    return pd.DataFrame.from_records(records).loc[:, SUMMARY_COLUMNS]


def validate_extension(query_results: pd.DataFrame) -> None:
    if not query_results["pruning_rate"].between(0, 1).all():
        raise ValueError("pruning_rate must be in [0, 1]")
    if not set(query_results["top1_same_as_full_dtw"].astype(int).unique()).issubset({0, 1}):
        raise ValueError("top1_same_as_full_dtw must contain only 0/1")
    if not query_results["topk_overlap_with_full_dtw"].between(0, 1).all():
        raise ValueError("topk_overlap_with_full_dtw must be in [0, 1]")
    if not (
        query_results["n_candidates_total"].astype(int)
        == query_results["n_candidates_pruned"].astype(int) + query_results["n_candidates_evaluated"].astype(int)
    ).all():
        raise ValueError("candidate counts must satisfy total = pruned + evaluated")
    if (query_results["max_bound_violation"] > 1e-8).any():
        raise ValueError("LB_New exceeded constrained DTW for at least one query")


def write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    with path.open("r", encoding="utf-8", newline="") as handle:
        next(csv.reader(handle))


def run(args: argparse.Namespace) -> dict[str, Path]:
    root = Path(__file__).resolve().parents[1]
    input_dir = root / args.input_dir if not Path(args.input_dir).is_absolute() else Path(args.input_dir)
    output_dir = root / args.output_dir if not Path(args.output_dir).is_absolute() else Path(args.output_dir)
    config_path = root / args.config if not Path(args.config).is_absolute() else Path(args.config)

    config = load_config(config_path)
    windows_columns = load_template_columns(root, WINDOWS_TEMPLATE)
    windows = load_windows(input_dir, windows_columns)
    validate_windows_against_config(windows, config)

    warm_up_kernels(
        window_lengths=config.window_lengths,
        radius_frac=args.keogh_radius_frac,
        constrained_dtw_batch=constrained_dtw_batch,
        constrained_dtw_distance=constrained_dtw_distance,
        lb_kim_batch=lb_kim_batch,
        lb_keogh_cascade_batch=lb_keogh_cascade_batch,
        lb_new_cascade_batch=lb_new_cascade_batch,
    )
    print(f"Numba kernels warmed up. Per-query timing uses median over {TIMING_REPEATS} repeats.")

    records: list[dict[str, Any]] = []
    next_query_id = 1
    for representation in [config.primary_representation, config.secondary_representation]:
        for window_length in config.window_lengths:
            group = windows[
                (windows["representation"] == representation)
                & (windows["window_length"].astype(int) == int(window_length))
            ].copy()
            materialized_group, arrays = materialize_group(group)
            group_records, next_query_id = evaluate_group(
                group_windows=materialized_group,
                group_arrays=arrays,
                query_limit=args.query_limit_per_group,
                top_k=args.top_k,
                radius_frac=args.keogh_radius_frac,
                overlap_fraction=config.overlap_fraction,
                query_id_start=next_query_id,
            )
            records.extend(group_records)
            print(f"Evaluated LB_New {representation} L{window_length}: {len(group_records)} queries")

    query_results = pd.DataFrame.from_records(records).loc[:, QUERY_COLUMNS]
    validate_extension(query_results)
    summary = summarize(query_results)

    outputs = {
        "query_results": output_dir / QUERY_OUTPUT,
        "summary": output_dir / SUMMARY_OUTPUT,
    }
    write_csv(query_results, outputs["query_results"])
    write_csv(summary, outputs["summary"])
    return outputs


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run analysis-only LB_New lower-bound extension.")
    parser.add_argument("--config", default="config.yaml")
    parser.add_argument("--input-dir", default="data")
    parser.add_argument("--output-dir", default="outputs/extensions")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--keogh-radius-frac", type=float, default=0.10)
    parser.add_argument(
        "--query-limit-per-group",
        type=int,
        default=50,
        help="Number of query windows per representation/window length group. Defaults to 50 for safe experiments.",
    )
    return parser


def main() -> None:
    args = build_arg_parser().parse_args()
    if args.top_k <= 0:
        raise ValueError("--top-k must be positive")
    if args.query_limit_per_group <= 0:
        raise ValueError("--query-limit-per-group must be positive")
    outputs = run(args)
    print("LB_New extension completed. Outputs written:")
    for label, path in outputs.items():
        print(f"- {label}: {path}")


if __name__ == "__main__":
    main()
