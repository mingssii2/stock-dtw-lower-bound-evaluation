"""Analysis-only experiment for LB_Keogh with cascading and early abandoning.

The PDTW-plugin paper emphasizes that lower-bound runtime matters, not only
tightness. This script tests a safe optimization idea from that framing:
use a cheap LB_Kim cascade to get/prune candidates, then compute LB_Keogh with
early abandoning against the current top-k cutoff. All pruning remains based on
valid lower bounds, so the retrieved top-k should match full DTW.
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
    WINDOWS_TEMPLATE,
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


QUERY_OUTPUT = "lb_keogh_ea_query_results_v1.csv"
SUMMARY_OUTPUT = "lb_keogh_ea_summary_v1.csv"
METHOD = "lb_keogh_ea"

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
    "n_candidates_pruned_by_kim",
    "n_candidates_pruned_by_keogh",
    "n_candidates_pruned",
    "n_candidates_evaluated",
    "pruning_rate",
    "top1_same_as_full_dtw",
    "topk_overlap_with_full_dtw",
    "lb_point_fraction_evaluated",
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
    "avg_pruned_by_kim_rate",
    "avg_pruned_by_keogh_rate",
    "avg_top1_agreement",
    "avg_topk_overlap",
    "avg_lb_point_fraction_evaluated",
    "notes",
]


@njit(cache=True)
def _envelope_1d(series: np.ndarray, radius: int) -> tuple[np.ndarray, np.ndarray]:
    n = series.shape[0]
    lower = np.empty(n, dtype=np.float64)
    upper = np.empty(n, dtype=np.float64)
    for i in range(n):
        start = i - radius
        if start < 0:
            start = 0
        end = i + radius
        if end >= n:
            end = n - 1
        lo = series[start]
        hi = series[start]
        for j in range(start + 1, end + 1):
            value = series[j]
            if value < lo:
                lo = value
            if value > hi:
                hi = value
        lower[i] = lo
        upper[i] = hi
    return lower, upper


@njit(cache=True)
def _lb_kim_values(query: np.ndarray, candidates: np.ndarray) -> np.ndarray:
    n_candidates = candidates.shape[0]
    n = query.shape[0]
    bounds = np.empty(n_candidates, dtype=np.float64)
    for i in range(n_candidates):
        first = query[0] - candidates[i, 0]
        last = query[n - 1] - candidates[i, n - 1]
        bounds[i] = math.sqrt(first * first + last * last)
    return bounds


@njit(cache=True)
def _lb_keogh_forward_ea(
    candidate: np.ndarray,
    lower_query: np.ndarray,
    upper_query: np.ndarray,
    cutoff_sq: float,
) -> tuple[float, int]:
    total = 0.0
    n = candidate.shape[0]
    for i in range(n):
        value = candidate[i]
        if value > upper_query[i]:
            diff = value - upper_query[i]
            total += diff * diff
        elif value < lower_query[i]:
            diff = lower_query[i] - value
            total += diff * diff
        if total > cutoff_sq:
            return math.sqrt(total), i + 1
    return math.sqrt(total), n


@njit(cache=True)
def _lb_keogh_reverse_ea(
    query: np.ndarray,
    candidate: np.ndarray,
    radius: int,
    cutoff_sq: float,
) -> tuple[float, int]:
    total = 0.0
    n = query.shape[0]
    for i in range(n):
        start = i - radius
        if start < 0:
            start = 0
        end = i + radius
        if end >= n:
            end = n - 1
        lo = candidate[start]
        hi = candidate[start]
        for j in range(start + 1, end + 1):
            value = candidate[j]
            if value < lo:
                lo = value
            if value > hi:
                hi = value
        value = query[i]
        if value > hi:
            diff = value - hi
            total += diff * diff
        elif value < lo:
            diff = lo - value
            total += diff * diff
        if total > cutoff_sq:
            return math.sqrt(total), i + 1
    return math.sqrt(total), n


@njit(cache=True)
def _insert_topk(
    best_distances: np.ndarray,
    best_indices: np.ndarray,
    n_best: int,
    candidate_index: int,
    distance: float,
) -> int:
    k = best_distances.shape[0]
    if n_best < k:
        pos = n_best
        n_best += 1
    elif distance < best_distances[k - 1]:
        pos = k - 1
    else:
        return n_best

    best_distances[pos] = distance
    best_indices[pos] = candidate_index
    while pos > 0 and best_distances[pos] < best_distances[pos - 1]:
        d_tmp = best_distances[pos - 1]
        i_tmp = best_indices[pos - 1]
        best_distances[pos - 1] = best_distances[pos]
        best_indices[pos - 1] = best_indices[pos]
        best_distances[pos] = d_tmp
        best_indices[pos] = i_tmp
        pos -= 1
    return n_best


@njit(cache=True)
def lb_keogh_ea_search(
    query: np.ndarray,
    candidates: np.ndarray,
    radius: int,
    top_k: int,
) -> tuple[np.ndarray, np.ndarray, int, int, int, int, int]:
    n_candidates = candidates.shape[0]
    n = query.shape[0]
    lb_kim = _lb_kim_values(query, candidates)
    order = np.argsort(lb_kim)
    lower_query, upper_query = _envelope_1d(query, radius)

    best_distances = np.empty(top_k, dtype=np.float64)
    best_indices = np.empty(top_k, dtype=np.int64)
    for i in range(top_k):
        best_distances[i] = 1.0e300
        best_indices[i] = -1

    n_best = 0
    cutoff = 1.0e150
    pruned_by_kim = 0
    pruned_by_keogh = 0
    dtw_evaluated = 0
    forward_points = 0
    reverse_points = 0

    for order_pos in range(n_candidates):
        candidate_pos = order[order_pos]
        if n_best >= top_k and lb_kim[candidate_pos] > cutoff:
            pruned_by_kim += 1
            continue

        cutoff_sq = cutoff * cutoff
        forward_bound, f_points = _lb_keogh_forward_ea(
            candidates[candidate_pos], lower_query, upper_query, cutoff_sq
        )
        forward_points += f_points
        if n_best >= top_k and forward_bound > cutoff:
            pruned_by_keogh += 1
            continue

        reverse_bound, r_points = _lb_keogh_reverse_ea(query, candidates[candidate_pos], radius, cutoff_sq)
        reverse_points += r_points
        bound = reverse_bound
        if forward_bound > reverse_bound:
            bound = forward_bound
        if n_best >= top_k and bound > cutoff:
            pruned_by_keogh += 1
            continue

        distance = constrained_dtw_distance(query, candidates[candidate_pos], radius, cutoff)
        dtw_evaluated += 1
        if distance < 1.0e299:
            n_best = _insert_topk(best_distances, best_indices, n_best, candidate_pos, distance)
            if n_best >= top_k:
                cutoff = best_distances[top_k - 1]

    return best_indices, best_distances, pruned_by_kim, pruned_by_keogh, dtw_evaluated, forward_points, reverse_points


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
        baseline_topk_ids = [str(eligible_rows.iloc[i]["window_id"]) for i in full_top_order]
        baseline_best_id = baseline_topk_ids[0]

        (
            (
                best_indices,
                best_distances,
                pruned_by_kim,
                pruned_by_keogh,
                dtw_evaluated,
                forward_points,
                reverse_points,
            ),
            runtime_ms,
        ) = time_median_ms(
            lambda: lb_keogh_ea_search(query_values, eligible_arrays, radius, top_k)
        )

        valid_best = [int(index) for index in best_indices if int(index) >= 0]
        if not valid_best:
            raise ValueError(f"{METHOD} produced no top-k candidates")
        topk_ids = [str(eligible_rows.iloc[index]["window_id"]) for index in valid_best]
        best_row = eligible_rows.iloc[valid_best[0]]
        best_distance = float(best_distances[0])
        top1_agreement = int(str(best_row["window_id"]) == baseline_best_id)
        topk_overlap = len(set(topk_ids) & set(baseline_topk_ids)) / k_eff
        pruned_total = int(pruned_by_kim + pruned_by_keogh)
        lb_point_fraction = (forward_points + reverse_points) / max(1, n_candidates_total * window_length * 2)

        results.append(
            {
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
                "n_candidates_pruned_by_kim": int(pruned_by_kim),
                "n_candidates_pruned_by_keogh": int(pruned_by_keogh),
                "n_candidates_pruned": pruned_total,
                "n_candidates_evaluated": int(dtw_evaluated),
                "pruning_rate": pruned_total / n_candidates_total,
                "top1_same_as_full_dtw": top1_agreement,
                "topk_overlap_with_full_dtw": topk_overlap,
                "lb_point_fraction_evaluated": lb_point_fraction,
                "notes": f"analysis_only;kim_ordered_cascade;keogh_early_abandon;radius={radius};top_k={top_k}",
            }
        )
        query_id += 1
    return results, query_id


def summarize(query_results: pd.DataFrame) -> pd.DataFrame:
    records: list[dict[str, Any]] = []
    for keys, group in query_results.groupby(["method", "representation", "window_length"], sort=False):
        method, representation, window_length = keys
        records.append(
            {
                "method": method,
                "representation": representation,
                "window_length": int(window_length),
                "n_queries": int(len(group)),
                "avg_runtime_ms": float(group["runtime_ms"].mean()),
                "median_runtime_ms": float(group["runtime_ms"].median()),
                "avg_pruning_rate": float(group["pruning_rate"].mean()),
                "avg_pruned_by_kim_rate": float(
                    (group["n_candidates_pruned_by_kim"] / group["n_candidates_total"]).mean()
                ),
                "avg_pruned_by_keogh_rate": float(
                    (group["n_candidates_pruned_by_keogh"] / group["n_candidates_total"]).mean()
                ),
                "avg_top1_agreement": float(group["top1_same_as_full_dtw"].mean()),
                "avg_topk_overlap": float(group["topk_overlap_with_full_dtw"].mean()),
                "avg_lb_point_fraction_evaluated": float(group["lb_point_fraction_evaluated"].mean()),
                "notes": "analysis_only_extension;not_part_of_locked_v1_schema",
            }
        )
    return pd.DataFrame.from_records(records).loc[:, SUMMARY_COLUMNS]


def validate_results(query_results: pd.DataFrame) -> None:
    if not query_results["pruning_rate"].between(0, 1).all():
        raise ValueError("pruning_rate must be in [0, 1]")
    if not query_results["topk_overlap_with_full_dtw"].between(0, 1).all():
        raise ValueError("topk_overlap_with_full_dtw must be in [0, 1]")
    if not set(query_results["top1_same_as_full_dtw"].astype(int).unique()).issubset({0, 1}):
        raise ValueError("top1_same_as_full_dtw must contain only 0/1")
    if not (
        query_results["n_candidates_total"].astype(int)
        == query_results["n_candidates_pruned"].astype(int) + query_results["n_candidates_evaluated"].astype(int)
    ).all():
        raise ValueError("candidate counts must satisfy total = pruned + evaluated")
    if not (query_results["top1_same_as_full_dtw"].astype(int) == 1).all():
        raise ValueError("LB_Keogh EA changed at least one top-1 result")
    if not (query_results["topk_overlap_with_full_dtw"].astype(float) == 1.0).all():
        raise ValueError("LB_Keogh EA changed at least one top-k result")


def write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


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
        lb_keogh_ea_search=lb_keogh_ea_search,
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
            print(f"Evaluated LB_Keogh EA {representation} L{window_length}: {len(group_records)} queries")

    query_results = pd.DataFrame.from_records(records).loc[:, QUERY_COLUMNS]
    validate_results(query_results)
    summary = summarize(query_results)
    outputs = {
        "query_results": output_dir / QUERY_OUTPUT,
        "summary": output_dir / SUMMARY_OUTPUT,
    }
    write_csv(query_results, outputs["query_results"])
    write_csv(summary, outputs["summary"])
    return outputs


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run analysis-only LB_Keogh early-abandoning experiment.")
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
    print("LB_Keogh EA extension completed. Outputs written:")
    for label, path in outputs.items():
        print(f"- {label}: {path}")


if __name__ == "__main__":
    main()
