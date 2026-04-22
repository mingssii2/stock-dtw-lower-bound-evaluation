"""Timing utilities: Numba warm-up and median-of-N wall-clock measurement.

Runtime numbers in this project run on commodity CPUs without controlled
thermal or scheduler state, so raw first-call timings are dominated by Numba
JIT cache load and cold CPU caches. The helpers here eliminate that bias by:

1. Invoking every @njit kernel once on representative dummy inputs before any
   measurement starts, so all AOT/JIT compilation, cache-file loads, and
   import-time side effects happen outside the timed path.
2. Optionally running each timed region N times and reporting the median.

Default ``TIMING_REPEATS`` is 1: after warm-up, one sample is sufficient when
each config already has many query observations (for example 500 in the current
main run and 50 in the appendix subset). The distribution across queries
already absorbs scheduler noise, and extra repeats multiply wall-clock cost
without changing the summary medians meaningfully. Override via
``TIMING_REPEATS=3`` for research-grade stability; the helper is structured so
the override is a one-line change.
"""
from __future__ import annotations

import math
import time
from typing import Any, Callable, Iterable

import numpy as np


TIMING_REPEATS = 1


def time_median_ms(fn: Callable[[], Any], repeats: int = TIMING_REPEATS) -> tuple[Any, float]:
    """Call ``fn`` ``repeats`` times. Return (last_result, median_runtime_ms).

    Uses ``perf_counter_ns`` for higher resolution than ``perf_counter`` on
    Windows, then converts to milliseconds at the end to keep the rest of the
    pipeline's unit conventions.
    """
    if repeats < 1:
        raise ValueError("repeats must be >= 1")
    samples_ns: list[int] = []
    result: Any = None
    for _ in range(repeats):
        t0 = time.perf_counter_ns()
        result = fn()
        samples_ns.append(time.perf_counter_ns() - t0)
    samples_ns.sort()
    median_ns = samples_ns[len(samples_ns) // 2]
    return result, median_ns / 1e6


def warm_up_kernels(
    *,
    window_lengths: Iterable[int],
    radius_frac: float,
    constrained_dtw_batch: Callable[..., Any] | None = None,
    constrained_dtw_distance: Callable[..., Any] | None = None,
    lb_kim_batch: Callable[..., Any] | None = None,
    lb_keogh_cascade_batch: Callable[..., Any] | None = None,
    lb_new_cascade_batch: Callable[..., Any] | None = None,
    lb_keogh_ea_search: Callable[..., Any] | None = None,
) -> None:
    """Trigger one invocation of each provided Numba kernel per window length.

    Only kernels passed as non-None are warmed up. The dummy arrays here use
    contiguous ``np.float64`` buffers matching the runtime call sites.
    """
    rng = np.random.default_rng(0)
    for window_length in window_lengths:
        radius = max(1, int(math.ceil(radius_frac * int(window_length))))
        query = rng.standard_normal(int(window_length)).astype(np.float64)
        candidates = rng.standard_normal((4, int(window_length))).astype(np.float64)
        if constrained_dtw_distance is not None:
            constrained_dtw_distance(query, candidates[0], radius, 1.0e150)
        if constrained_dtw_batch is not None:
            constrained_dtw_batch(query, candidates, radius)
        if lb_kim_batch is not None:
            lb_kim_batch(query, candidates)
        if lb_keogh_cascade_batch is not None:
            lb_keogh_cascade_batch(query, candidates, radius)
        if lb_new_cascade_batch is not None:
            lb_new_cascade_batch(query, candidates, radius)
        if lb_keogh_ea_search is not None:
            lb_keogh_ea_search(query, candidates, radius, 3)
