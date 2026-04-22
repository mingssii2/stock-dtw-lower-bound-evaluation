"""Evaluation pipeline for DTW similarity search with lower bounds.

The v1 pipeline reads rolling-window data, applies retrieval-time trivial
match filtering, evaluates constrained DTW plus LB_Kim/LB_Keogh screens, and
writes the final evaluation CSVs for reporting.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd
import yaml

try:
    from numba import njit
except ImportError as exc:  # pragma: no cover
    raise RuntimeError("numba is required. Install with: pip install -r requirements.txt") from exc

from timing_utils import TIMING_REPEATS, time_median_ms, warm_up_kernels


WINDOWS_TEMPLATE = "windows_template.csv"
QUERY_RESULTS_TEMPLATE = "query_results_template.csv"
METHOD_SUMMARY_TEMPLATE = "method_summary_template.csv"
WINDOW_LENGTH_SUMMARY_TEMPLATE = "window_length_summary_template.csv"
REPRESENTATION_SUMMARY_TEMPLATE = "representation_summary_template.csv"
CASE_STUDY_MANIFEST_TEMPLATE = "case_study_manifest_template.csv"
SCHEMA_DIR = "schemas"

INPUT_WINDOWS_FILE = "windows_v1.csv"
OUTPUT_FILES = {
    "query_results": "query_results_v1.csv",
    "method_summary": "method_summary_v1.csv",
    "window_length_summary": "window_length_summary_v1.csv",
    "representation_summary": "representation_summary_v1.csv",
    "case_study_manifest": "case_study_manifest_v1.csv",
}

METHODS = ["full_dtw", "lb_kim", "lb_keogh"]
LOWER_BOUND_METHODS = ["lb_kim", "lb_keogh"]
EPSILON = 1e-12


@dataclass(frozen=True)
class EvalConfig:
    primary_representation: str
    secondary_representation: str
    baseline_method: str
    lower_bounds: list[str]
    window_lengths: list[int]
    exclude_exact_self_match: bool
    overlap_fraction: float


@dataclass
class QueryBaseline:
    best_window_id: str
    best_ticker: str
    best_market: str
    best_distance: float
    topk_ids: list[str]
    full_distances: np.ndarray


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


def load_config(config_path: Path) -> EvalConfig:
    with config_path.open("r", encoding="utf-8") as handle:
        raw_config = yaml.safe_load(handle) or {}

    scope_config = raw_config.get("scope", {})
    window_config = raw_config.get("windows", {})
    trivial_config = window_config.get("trivial_match_rule", {}) or {}

    config = EvalConfig(
        primary_representation=scope_config.get("primary_representation"),
        secondary_representation=scope_config.get("secondary_representation"),
        baseline_method=scope_config.get("baseline_method"),
        lower_bounds=list(scope_config.get("lower_bounds", [])),
        window_lengths=[int(length) for length in window_config.get("lengths", [])],
        exclude_exact_self_match=bool(trivial_config.get("exclude_exact_self_match")),
        overlap_fraction=float(trivial_config.get("exclude_same_ticker_overlap_gt_fraction")),
    )

    if config.primary_representation != "price_z":
        raise ValueError("Locked primary representation must be 'price_z'")
    if config.secondary_representation != "ret_1d":
        raise ValueError("Locked secondary representation must be 'ret_1d'")
    if config.baseline_method != "full_dtw":
        raise ValueError("Locked baseline method must be 'full_dtw'")
    if config.lower_bounds != ["lb_kim", "lb_keogh"]:
        raise ValueError(f"Locked lower bounds must be ['lb_kim', 'lb_keogh'], got {config.lower_bounds}")
    if config.window_lengths != [20, 40, 60]:
        raise ValueError(f"Locked window lengths must be [20, 40, 60], got {config.window_lengths}")
    if config.exclude_exact_self_match is not True:
        raise ValueError("Trivial-match rule must exclude exact self-match")
    if not math.isclose(config.overlap_fraction, 0.50, rel_tol=0.0, abs_tol=1e-12):
        raise ValueError(f"Trivial-match overlap fraction must be 0.50, got {config.overlap_fraction}")
    return config


def parse_series(series_json: str, expected_length: int, window_id: str) -> np.ndarray:
    values = np.asarray(json.loads(series_json), dtype=np.float64)
    if values.ndim != 1:
        raise ValueError(f"series_json must decode to a 1D array for {window_id}")
    if len(values) != expected_length:
        raise ValueError(f"series_json length mismatch for {window_id}: expected {expected_length}, got {len(values)}")
    if not np.isfinite(values).all():
        raise ValueError(f"series_json contains non-finite values for {window_id}")
    return values


def load_windows(input_dir: Path, template_columns: list[str]) -> pd.DataFrame:
    windows_path = input_dir / INPUT_WINDOWS_FILE
    if not windows_path.exists():
        raise FileNotFoundError(f"Missing v1 window file: {windows_path}")
    windows = pd.read_csv(windows_path)
    windows = enforce_template_schema(windows, template_columns, "v1 windows")
    if windows["window_id"].duplicated().any():
        examples = windows.loc[windows["window_id"].duplicated(keep=False), "window_id"].head(10).tolist()
        raise ValueError(f"Duplicate window_id values found: {examples}")
    if not set(windows["split_role"].unique()).issubset({"query", "candidate"}):
        raise ValueError("split_role must contain only query/candidate")
    if not windows["n_points"].astype(int).eq(windows["window_length"].astype(int)).all():
        raise ValueError("n_points must match window_length for all windows")
    for column in ["window_length", "start_idx", "end_idx", "n_points"]:
        windows[column] = windows[column].astype(int)
    return windows


def validate_windows_against_config(windows: pd.DataFrame, config: EvalConfig) -> None:
    representations = set(windows["representation"].unique())
    expected_representations = {config.primary_representation, config.secondary_representation}
    if representations != expected_representations:
        raise ValueError(f"Expected representations {expected_representations}, got {representations}")
    lengths = set(windows["window_length"].astype(int).unique())
    expected_lengths = set(config.window_lengths)
    if lengths != expected_lengths:
        raise ValueError(f"Expected window lengths {expected_lengths}, got {lengths}")
    required_groups = windows.groupby(["representation", "window_length", "split_role"]).size()
    for representation in [config.primary_representation, config.secondary_representation]:
        for window_length in config.window_lengths:
            for split_role in ["query", "candidate"]:
                if (representation, window_length, split_role) not in required_groups:
                    raise ValueError(f"Missing {split_role} windows for {representation} length {window_length}")


def materialize_group(group: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
    ordered = group.reset_index(drop=True).copy()
    arrays = np.vstack(
        [parse_series(row.series_json, int(row.window_length), row.window_id) for row in ordered.itertuples(index=False)]
    )
    return ordered, arrays


@njit(cache=True)
def constrained_dtw_distance(query: np.ndarray, candidate: np.ndarray, radius: int, cutoff: float) -> float:
    n = query.shape[0]
    inf = 1.0e300
    prev = np.empty(n + 1, dtype=np.float64)
    curr = np.empty(n + 1, dtype=np.float64)
    for j in range(n + 1):
        prev[j] = inf
        curr[j] = inf
    prev[0] = 0.0
    cutoff_sq = cutoff * cutoff

    for i in range(1, n + 1):
        for j in range(n + 1):
            curr[j] = inf
        j_start = i - radius
        if j_start < 1:
            j_start = 1
        j_end = i + radius
        if j_end > n:
            j_end = n

        row_min = inf
        qi = query[i - 1]
        for j in range(j_start, j_end + 1):
            diff = qi - candidate[j - 1]
            cost = diff * diff
            best_prev = prev[j]
            if curr[j - 1] < best_prev:
                best_prev = curr[j - 1]
            if prev[j - 1] < best_prev:
                best_prev = prev[j - 1]
            value = cost + best_prev
            curr[j] = value
            if value < row_min:
                row_min = value

        if row_min > cutoff_sq:
            return inf
        temp = prev
        prev = curr
        curr = temp

    if prev[n] >= inf / 2:
        return inf
    return math.sqrt(prev[n])


@njit(cache=True)
def constrained_dtw_batch(query: np.ndarray, candidates: np.ndarray, radius: int) -> np.ndarray:
    n_candidates = candidates.shape[0]
    distances = np.empty(n_candidates, dtype=np.float64)
    for i in range(n_candidates):
        distances[i] = constrained_dtw_distance(query, candidates[i], radius, 1.0e150)
    return distances


@njit(cache=True)
def lb_kim_batch(query: np.ndarray, candidates: np.ndarray) -> np.ndarray:
    n_candidates = candidates.shape[0]
    n = query.shape[0]
    bounds = np.empty(n_candidates, dtype=np.float64)
    q_first = query[0]
    q_last = query[n - 1]
    for i in range(n_candidates):
        d0 = q_first - candidates[i, 0]
        d1 = q_last - candidates[i, n - 1]
        bounds[i] = math.sqrt(d0 * d0 + d1 * d1)
    return bounds


@njit(cache=True)
def envelope(query: np.ndarray, radius: int) -> tuple[np.ndarray, np.ndarray]:
    n = query.shape[0]
    lower = np.empty(n, dtype=np.float64)
    upper = np.empty(n, dtype=np.float64)
    for i in range(n):
        start = i - radius
        if start < 0:
            start = 0
        end = i + radius
        if end >= n:
            end = n - 1

        lo = query[start]
        hi = query[start]
        for j in range(start + 1, end + 1):
            value = query[j]
            if value < lo:
                lo = value
            if value > hi:
                hi = value
        lower[i] = lo
        upper[i] = hi
    return lower, upper


@njit(cache=True)
def lb_keogh_batch(candidates: np.ndarray, lower: np.ndarray, upper: np.ndarray) -> np.ndarray:
    n_candidates = candidates.shape[0]
    n = candidates.shape[1]
    bounds = np.empty(n_candidates, dtype=np.float64)
    for i in range(n_candidates):
        total = 0.0
        for j in range(n):
            value = candidates[i, j]
            if value > upper[j]:
                diff = value - upper[j]
                total += diff * diff
            elif value < lower[j]:
                diff = lower[j] - value
                total += diff * diff
        bounds[i] = math.sqrt(total)
    return bounds


@njit(cache=True)
def lb_keogh_cascade_batch(query: np.ndarray, candidates: np.ndarray, radius: int) -> np.ndarray:
    """Two-way LB_Keogh: max(LB_Keogh(candidate, query), LB_Keogh(query, candidate)).

    LB_Keogh is not symmetric. Taking the maximum of both valid directions keeps
    a valid lower bound for constrained DTW while usually making pruning tighter.
    """
    lower_query, upper_query = envelope(query, radius)
    forward = lb_keogh_batch(candidates, lower_query, upper_query)
    n_candidates = candidates.shape[0]
    n = candidates.shape[1]
    cascaded = np.empty(n_candidates, dtype=np.float64)

    for i in range(n_candidates):
        lower_candidate, upper_candidate = envelope(candidates[i], radius)
        reverse_total = 0.0
        for j in range(n):
            value = query[j]
            if value > upper_candidate[j]:
                diff = value - upper_candidate[j]
                reverse_total += diff * diff
            elif value < lower_candidate[j]:
                diff = lower_candidate[j] - value
                reverse_total += diff * diff
        reverse = math.sqrt(reverse_total)
        if reverse > forward[i]:
            cascaded[i] = reverse
        else:
            cascaded[i] = forward[i]

    return cascaded


def eligible_candidate_mask(query_row: pd.Series, candidates: pd.DataFrame, overlap_fraction: float) -> np.ndarray:
    mask = np.ones(len(candidates), dtype=bool)
    same_id = candidates["window_id"].to_numpy() == query_row["window_id"]
    if same_id.any():
        mask &= ~same_id
    same_ticker = candidates["ticker"].to_numpy() == query_row["ticker"]
    overlap_start = np.maximum(candidates["start_idx"].to_numpy(dtype=int), int(query_row["start_idx"]))
    overlap_end = np.minimum(candidates["end_idx"].to_numpy(dtype=int), int(query_row["end_idx"]))
    overlap_points = np.maximum(0, overlap_end - overlap_start + 1)
    overlap_threshold = overlap_fraction * int(query_row["window_length"])
    mask &= ~(same_ticker & (overlap_points > overlap_threshold))
    return mask


def topk_order(distances: np.ndarray, k: int) -> np.ndarray:
    if len(distances) == 0:
        return np.empty(0, dtype=np.int64)
    k_eff = min(k, len(distances))
    partition = np.argpartition(distances, k_eff - 1)[:k_eff]
    return partition[np.argsort(distances[partition], kind="mergesort")]


def compute_lb_tightness(bounds: np.ndarray, full_distances: np.ndarray) -> float:
    valid = np.isfinite(bounds) & np.isfinite(full_distances) & (full_distances > 0)
    if not valid.any():
        return float("nan")
    return float(np.mean(bounds[valid] / full_distances[valid]))


def make_result_row(
    query_id: int,
    query_row: pd.Series,
    method: str,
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
    notes: str,
) -> dict[str, Any]:
    pruning_rate = n_candidates_pruned / n_candidates_total if n_candidates_total else 0.0
    return {
        "query_id": query_id,
        "query_window_id": query_row["window_id"],
        "query_ticker": query_row["ticker"],
        "query_market": query_row["market"],
        "representation": query_row["representation"],
        "window_length": int(query_row["window_length"]),
        "method": method,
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
        "notes": notes,
    }


def _run_lb_bounds(method: str, query_values: np.ndarray, eligible_arrays: np.ndarray, radius: int) -> np.ndarray:
    if method == "lb_kim":
        return lb_kim_batch(query_values, eligible_arrays)
    if method == "lb_keogh":
        return lb_keogh_cascade_batch(query_values, eligible_arrays, radius)
    raise ValueError(f"Unsupported lower-bound method: {method}")


def _run_lb_dtw_loop(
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


def evaluate_lower_bound(
    method: str,
    query_values: np.ndarray,
    eligible_arrays: np.ndarray,
    eligible_rows: pd.DataFrame,
    baseline: QueryBaseline,
    radius: int,
    top_k: int,
) -> tuple[pd.Series, float, int, int, float, float, float, list[str], float]:
    bounds, lb_runtime_ms = time_median_ms(
        lambda: _run_lb_bounds(method, query_values, eligible_arrays, radius)
    )

    (best_distances, best_indices, evaluated_indices), dtw_runtime_ms = time_median_ms(
        lambda: _run_lb_dtw_loop(bounds, query_values, eligible_arrays, radius, top_k)
    )
    runtime_ms = lb_runtime_ms + dtw_runtime_ms
    if not best_indices:
        raise ValueError(f"{method} evaluated no candidate distances")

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
    )


def evaluate_group(
    group_windows: pd.DataFrame,
    group_arrays: np.ndarray,
    query_limit: int | None,
    top_k: int,
    radius_frac: float,
    overlap_fraction: float,
    query_id_start: int,
) -> tuple[list[dict[str, Any]], int]:
    queries = group_windows[group_windows["split_role"] == "query"].reset_index(drop=False).rename(columns={"index": "array_pos"})
    candidates = group_windows[group_windows["split_role"] == "candidate"].reset_index(drop=False).rename(columns={"index": "array_pos"})
    if query_limit is not None:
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
        mask = eligible_candidate_mask(query_row, candidates, overlap_fraction)
        if not mask.any():
            raise ValueError(f"Query has zero eligible candidates after trivial-match filtering: {query_row['window_id']}")

        eligible_rows = candidates.loc[mask].reset_index(drop=True)
        eligible_arrays = candidate_arrays[mask]
        n_candidates_total = len(eligible_rows)
        k_eff = min(top_k, n_candidates_total)

        full_distances, runtime_ms = time_median_ms(
            lambda: constrained_dtw_batch(query_values, eligible_arrays, radius)
        )
        full_top_order = topk_order(full_distances, top_k)
        best_pos = int(full_top_order[0])
        best_row = eligible_rows.iloc[best_pos]
        best_distance = float(full_distances[best_pos])
        baseline_topk_ids = [str(eligible_rows.iloc[i]["window_id"]) for i in full_top_order]
        baseline = QueryBaseline(
            best_window_id=str(best_row["window_id"]),
            best_ticker=str(best_row["ticker"]),
            best_market=str(best_row["market"]),
            best_distance=best_distance,
            topk_ids=baseline_topk_ids,
            full_distances=full_distances,
        )

        results.append(
            make_result_row(
                query_id=query_id,
                query_row=query_row,
                method="full_dtw",
                best_row=best_row,
                best_distance=best_distance,
                runtime_ms=runtime_ms,
                n_candidates_total=n_candidates_total,
                n_candidates_pruned=0,
                n_candidates_evaluated=n_candidates_total,
                top1_agreement=1,
                topk_overlap=1.0,
                lb_runtime_ms=float("nan"),
                dtw_runtime_after_pruning_ms=runtime_ms,
                lb_tightness_mean=float("nan"),
                notes=f"constrained_dtw_radius={radius};top_k={top_k}",
            )
        )

        for method in LOWER_BOUND_METHODS:
            (
                lb_best_row,
                lb_best_distance,
                pruned_count,
                evaluated_count,
                lb_runtime_total_ms,
                lb_runtime_ms,
                dtw_runtime_after_pruning_ms,
                lb_topk_ids,
                lb_tightness,
            ) = evaluate_lower_bound(method, query_values, eligible_arrays, eligible_rows, baseline, radius, top_k)
            overlap = len(set(lb_topk_ids) & set(baseline.topk_ids)) / k_eff
            top1_agreement = int(str(lb_best_row["window_id"]) == baseline.best_window_id)
            method_note = (
                "lb_keogh=cascaded_two_way" if method == "lb_keogh" else "lb_kim=endpoints"
            )
            results.append(
                make_result_row(
                    query_id=query_id,
                    query_row=query_row,
                    method=method,
                    best_row=lb_best_row,
                    best_distance=lb_best_distance,
                    runtime_ms=lb_runtime_total_ms,
                    n_candidates_total=n_candidates_total,
                    n_candidates_pruned=pruned_count,
                    n_candidates_evaluated=evaluated_count,
                    top1_agreement=top1_agreement,
                    topk_overlap=overlap,
                    lb_runtime_ms=lb_runtime_ms,
                    dtw_runtime_after_pruning_ms=dtw_runtime_after_pruning_ms,
                    lb_tightness_mean=lb_tightness,
                    notes=f"constrained_dtw_radius={radius};top_k={top_k};{method_note}",
                )
            )
        query_id += 1
    return results, query_id


def evaluate_all(
    windows: pd.DataFrame,
    config: EvalConfig,
    query_limit_per_group: int | None,
    top_k: int,
    radius_frac: float,
    query_results_columns: list[str],
) -> pd.DataFrame:
    records: list[dict[str, Any]] = []
    next_query_id = 1
    for representation in [config.primary_representation, config.secondary_representation]:
        for window_length in config.window_lengths:
            group = windows[
                (windows["representation"] == representation)
                & (windows["window_length"].astype(int) == int(window_length))
            ].copy()
            if group.empty:
                raise ValueError(f"No windows found for {representation} length {window_length}")
            materialized_group, arrays = materialize_group(group)
            group_records, next_query_id = evaluate_group(
                group_windows=materialized_group,
                group_arrays=arrays,
                query_limit=query_limit_per_group,
                top_k=top_k,
                radius_frac=radius_frac,
                overlap_fraction=config.overlap_fraction,
                query_id_start=next_query_id,
            )
            records.extend(group_records)
            print(
                f"Evaluated {representation} L{window_length}: "
                f"{len(group_records) // len(METHODS)} queries, {len(group_records)} result rows"
            )

    query_results = pd.DataFrame.from_records(records)
    return enforce_template_schema(query_results, query_results_columns, "query results")


def summarize_method(query_results: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    records: list[dict[str, Any]] = []
    for keys, group in query_results.groupby(["method", "representation", "window_length"], sort=False):
        method, representation, window_length = keys
        avg_pruning = float(group["pruning_rate"].mean())
        avg_lb_runtime = float(group["lb_runtime_ms"].mean()) if method in LOWER_BOUND_METHODS else float("nan")
        efficiency = avg_pruning / max(avg_lb_runtime, EPSILON) if method in LOWER_BOUND_METHODS else 0.0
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
                "avg_lb_tightness": float(group["lb_tightness_mean"].mean())
                if method in LOWER_BOUND_METHODS
                else float("nan"),
                "efficiency_score": efficiency,
            }
        )
    return enforce_template_schema(pd.DataFrame.from_records(records), columns, "method summary")


def summarize_window_length(query_results: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    records: list[dict[str, Any]] = []
    for keys, group in query_results.groupby(["window_length", "representation", "method"], sort=False):
        window_length, representation, method = keys
        avg_pruning = float(group["pruning_rate"].mean())
        avg_lb_runtime = float(group["lb_runtime_ms"].mean()) if method in LOWER_BOUND_METHODS else float("nan")
        efficiency = avg_pruning / max(avg_lb_runtime, EPSILON) if method in LOWER_BOUND_METHODS else 0.0
        records.append(
            {
                "window_length": int(window_length),
                "representation": representation,
                "method": method,
                "avg_runtime_ms": float(group["runtime_ms"].mean()),
                "avg_pruning_rate": avg_pruning,
                "avg_top1_agreement": float(group["top1_same_as_full_dtw"].mean()),
                "avg_topk_overlap": float(group["topk_overlap_with_full_dtw"].mean()),
                "efficiency_score": efficiency,
            }
        )
    return enforce_template_schema(pd.DataFrame.from_records(records), columns, "window length summary")


def summarize_representation(query_results: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    records: list[dict[str, Any]] = []
    for keys, group in query_results.groupby(["representation", "window_length", "method"], sort=False):
        representation, window_length, method = keys
        avg_pruning = float(group["pruning_rate"].mean())
        avg_lb_runtime = float(group["lb_runtime_ms"].mean()) if method in LOWER_BOUND_METHODS else float("nan")
        efficiency = avg_pruning / max(avg_lb_runtime, EPSILON) if method in LOWER_BOUND_METHODS else 0.0
        records.append(
            {
                "representation": representation,
                "window_length": int(window_length),
                "method": method,
                "avg_runtime_ms": float(group["runtime_ms"].mean()),
                "avg_pruning_rate": avg_pruning,
                "avg_top1_agreement": float(group["top1_same_as_full_dtw"].mean()),
                "avg_topk_overlap": float(group["topk_overlap_with_full_dtw"].mean()),
                "efficiency_score": efficiency,
            }
        )
    return enforce_template_schema(pd.DataFrame.from_records(records), columns, "representation summary")


def create_case_study_manifest(query_results: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    records: list[dict[str, Any]] = []
    full_rows = query_results[query_results["method"] == "full_dtw"].copy()
    lb_rows = query_results[query_results["method"].isin(LOWER_BOUND_METHODS)].copy()
    lb_rows["query_efficiency"] = lb_rows["pruning_rate"] / np.maximum(lb_rows["lb_runtime_ms"], EPSILON)

    for keys, group in full_rows.groupby(["representation", "window_length"], sort=False):
        representation, window_length = keys
        full_group = group.sort_values("query_id")
        candidate_lb = lb_rows[
            (lb_rows["representation"] == representation)
            & (lb_rows["window_length"].astype(int) == int(window_length))
            & (lb_rows["top1_same_as_full_dtw"].astype(int) == 1)
        ].copy()
        if candidate_lb.empty:
            chosen_full = full_group.iloc[0]
            records.append(
                {
                    "query_id": int(chosen_full["query_id"]),
                    "query_window_id": chosen_full["query_window_id"],
                    "query_ticker": chosen_full["query_ticker"],
                    "query_market": chosen_full["query_market"],
                    "representation": representation,
                    "window_length": int(window_length),
                    "full_dtw_best_match_window_id": chosen_full["best_match_window_id"],
                    "full_dtw_best_match_ticker": chosen_full["best_match_ticker"],
                    "best_lb_method": "",
                    "best_lb_match_window_id": "",
                    "best_lb_match_ticker": "",
                    "reason_for_selection": "No lower-bound method matched full_dtw top1 for this group.",
                }
            )
            continue

        candidate_lb = candidate_lb.sort_values(
            ["query_efficiency", "runtime_ms", "query_id"],
            ascending=[False, True, True],
            kind="mergesort",
        )
        chosen_lb = candidate_lb.iloc[0]
        chosen_full = full_rows[
            (full_rows["query_id"].astype(int) == int(chosen_lb["query_id"]))
            & (full_rows["method"] == "full_dtw")
        ].iloc[0]
        records.append(
            {
                "query_id": int(chosen_full["query_id"]),
                "query_window_id": chosen_full["query_window_id"],
                "query_ticker": chosen_full["query_ticker"],
                "query_market": chosen_full["query_market"],
                "representation": representation,
                "window_length": int(window_length),
                "full_dtw_best_match_window_id": chosen_full["best_match_window_id"],
                "full_dtw_best_match_ticker": chosen_full["best_match_ticker"],
                "best_lb_method": chosen_lb["method"],
                "best_lb_match_window_id": chosen_lb["best_match_window_id"],
                "best_lb_match_ticker": chosen_lb["best_match_ticker"],
                "reason_for_selection": "Highest per-query efficiency among lower-bound methods matching full_dtw top1; ties prefer lower runtime.",
            }
        )
    return enforce_template_schema(pd.DataFrame.from_records(records), columns, "case study manifest")


def validate_metrics(query_results: pd.DataFrame) -> None:
    if not query_results["pruning_rate"].between(0, 1).all():
        raise ValueError("pruning_rate must be in [0, 1]")
    if not set(query_results["top1_same_as_full_dtw"].astype(int).unique()).issubset({0, 1}):
        raise ValueError("top1_same_as_full_dtw must contain only 0/1")
    if not query_results["topk_overlap_with_full_dtw"].between(0, 1).all():
        raise ValueError("topk_overlap_with_full_dtw must be in [0, 1]")

    lb_rows = query_results[query_results["method"].isin(LOWER_BOUND_METHODS)]
    if not (
        lb_rows["n_candidates_total"].astype(int)
        == lb_rows["n_candidates_pruned"].astype(int) + lb_rows["n_candidates_evaluated"].astype(int)
    ).all():
        raise ValueError("Lower-bound rows must satisfy total = pruned + evaluated")

    full_rows = query_results[query_results["method"] == "full_dtw"]
    if not (full_rows["n_candidates_pruned"].astype(int) == 0).all():
        raise ValueError("full_dtw rows must have n_candidates_pruned=0")
    if not (full_rows["pruning_rate"].astype(float) == 0.0).all():
        raise ValueError("full_dtw rows must have pruning_rate=0")


def write_csv(df: pd.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)


def run_pipeline(args: argparse.Namespace) -> dict[str, Path]:
    root = Path(__file__).resolve().parents[1]
    config_path = Path(args.config)
    if not config_path.is_absolute():
        config_path = root / config_path
    input_dir = Path(args.input_dir)
    if not input_dir.is_absolute():
        input_dir = root / input_dir
    output_dir = Path(args.output_dir)
    if not output_dir.is_absolute():
        output_dir = root / output_dir

    if args.top_k <= 0:
        raise ValueError("--top-k must be positive")
    if args.keogh_radius_frac <= 0:
        raise ValueError("--keogh-radius-frac must be positive")
    query_limit = args.query_limit_per_group
    if query_limit is not None and query_limit <= 0:
        raise ValueError("--query-limit-per-group must be positive when provided")

    config = load_config(config_path)
    template_columns = {
        "windows": load_template_columns(root, WINDOWS_TEMPLATE),
        "query_results": load_template_columns(root, QUERY_RESULTS_TEMPLATE),
        "method_summary": load_template_columns(root, METHOD_SUMMARY_TEMPLATE),
        "window_length_summary": load_template_columns(root, WINDOW_LENGTH_SUMMARY_TEMPLATE),
        "representation_summary": load_template_columns(root, REPRESENTATION_SUMMARY_TEMPLATE),
        "case_study_manifest": load_template_columns(root, CASE_STUDY_MANIFEST_TEMPLATE),
    }

    windows = load_windows(input_dir, template_columns["windows"])
    validate_windows_against_config(windows, config)

    warm_up_kernels(
        window_lengths=config.window_lengths,
        radius_frac=args.keogh_radius_frac,
        constrained_dtw_batch=constrained_dtw_batch,
        constrained_dtw_distance=constrained_dtw_distance,
        lb_kim_batch=lb_kim_batch,
        lb_keogh_cascade_batch=lb_keogh_cascade_batch,
    )
    print(f"Numba kernels warmed up. Per-query timing uses median over {TIMING_REPEATS} repeats.")

    query_results = evaluate_all(
        windows=windows,
        config=config,
        query_limit_per_group=query_limit,
        top_k=args.top_k,
        radius_frac=args.keogh_radius_frac,
        query_results_columns=template_columns["query_results"],
    )
    validate_metrics(query_results)

    method_summary = summarize_method(query_results, template_columns["method_summary"])
    window_length_summary = summarize_window_length(query_results, template_columns["window_length_summary"])
    representation_summary = summarize_representation(query_results, template_columns["representation_summary"])
    case_study_manifest = create_case_study_manifest(query_results, template_columns["case_study_manifest"])

    outputs = {
        "query_results": output_dir / OUTPUT_FILES["query_results"],
        "method_summary": output_dir / OUTPUT_FILES["method_summary"],
        "window_length_summary": output_dir / OUTPUT_FILES["window_length_summary"],
        "representation_summary": output_dir / OUTPUT_FILES["representation_summary"],
        "case_study_manifest": output_dir / OUTPUT_FILES["case_study_manifest"],
    }
    write_csv(query_results, outputs["query_results"])
    write_csv(method_summary, outputs["method_summary"])
    write_csv(window_length_summary, outputs["window_length_summary"])
    write_csv(representation_summary, outputs["representation_summary"])
    write_csv(case_study_manifest, outputs["case_study_manifest"])

    for key, output_path in outputs.items():
        validate_written_schema(output_path, template_columns[key])
    return outputs


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run DTW/lower-bound similarity evaluation over v1 rolling windows."
    )
    parser.add_argument(
        "--config",
        default="config.yaml",
        help="Path to config.yaml. Relative paths are resolved from the repository root.",
    )
    parser.add_argument(
        "--input-dir",
        default="data",
        help="Directory containing windows_v1.csv. Relative paths are resolved from the repository root.",
    )
    parser.add_argument(
        "--output-dir",
        default="outputs",
        help="Directory for evaluation output CSVs. Relative paths are resolved from the repository root.",
    )
    parser.add_argument("--top-k", type=int, default=5, help="K used for top-k overlap metrics.")
    parser.add_argument(
        "--keogh-radius-frac",
        type=float,
        default=0.10,
        help="Sakoe-Chiba radius fraction used for constrained DTW and LB_Keogh.",
    )
    parser.add_argument(
        "--query-limit-per-group",
        type=int,
        help="Optional smoke-test limit on query windows per representation/window-length group.",
    )
    return parser


def main() -> None:
    args = build_arg_parser().parse_args()
    outputs = run_pipeline(args)
    print("Evaluation pipeline completed. Outputs written:")
    for label, path in outputs.items():
        print(f"- {label}: {path}")


if __name__ == "__main__":
    main()
