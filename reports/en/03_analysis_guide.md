# Analysis Guide

This document explains the inputs available to the analysis stage and how to use them to answer the project questions.

## Main Questions

1. How many DTW computations do `lb_kim` and `lb_keogh` avoid?
2. Do the lower-bound methods preserve the nearest-neighbor results of `full_dtw`?
3. Which method is more efficient after accounting for lower-bound runtime?
4. How do the results change across representations (`price_z`, `ret_1d`) and window lengths (`20`, `40`, `60`)?
5. Do the results remain consistent when the dataset includes both US and Thai stocks?
6. Which case studies best explain the behavior of the methods?

## Analysis Inputs

### `outputs/method_summary_v1.csv`

This is the primary result table. It contains averaged metrics by method, representation, and window length.

Important columns:

- `method`
- `representation`
- `window_length`
- `n_queries`
- `avg_runtime_ms`
- `avg_pruning_rate`
- `avg_top1_agreement`
- `avg_topk_overlap`
- `avg_lb_tightness`
- `efficiency_score`

Use it to:

- Build final report summary tables.
- Compare `lb_kim` and `lb_keogh`.
- Explain which method prunes more and which method is more efficient.
- Treat it as the main result table for the 20-stock experiment.

### `outputs/query_results_v1.csv`

This file contains query-level results and is the best input for detailed diagnostics and distribution plots.

Important columns:

- `query_window_id`
- `method`
- `runtime_ms`
- `n_candidates_total`
- `n_candidates_pruned`
- `n_candidates_evaluated`
- `pruning_rate`
- `top1_same_as_full_dtw`
- `topk_overlap_with_full_dtw`
- `lb_runtime_ms`
- `dtw_runtime_after_pruning_ms`
- `lb_tightness_mean`

Use it to:

- Plot runtime and pruning distributions.
- Inspect outlier queries.
- Verify that lower-bound methods match `full_dtw`.
- Add diagnostics such as one-way vs two-way LB_Keogh.

### `outputs/analysis/runtime_tradeoff_summary_v1.csv`

This analysis-only table is derived from `query_results_v1.csv`. It identifies the fastest method by wall-clock runtime, not just the method with the highest pruning rate.

Important columns:

- `fastest_method_by_mean`
- `fastest_method_by_median`
- `best_lower_bound_method_by_mean`
- `best_lower_bound_pruning_rate`
- `speedup_fastest_mean_vs_full_dtw`
- `speedup_best_lb_mean_vs_full_dtw`
- `runtime_interpretation`

Use it to:

- Answer which method is fastest overall for each representation/window length.
- Separate "prunes many candidates" from "fastest in wall-clock time".
- Explain cases where a lower bound prunes many candidates but still does not beat `full_dtw` runtime.
- Compare `median` with `mean` to check sensitivity to cold-start or runtime outliers.

### `outputs/analysis/query_runtime_winner_counts_v1.csv`

This analysis-only table counts which method has the lowest runtime at the query level.

Important columns:

- `method`
- `n_queries`
- `n_query_wins`
- `win_rate`
- `median_winning_margin_ms`

Use it to:

- Build stacked or grouped bars showing how often each method wins.
- Check whether average runtime is dominated by outliers.
- Support a more nuanced fastest-overall-method discussion.

### `outputs/window_length_summary_v1.csv`

Use this file to analyze results by window length.

Use it to:

- Compare how longer windows affect runtime and pruning.
- Explain whether lower-bound tightness changes with the window length.

### `outputs/representation_summary_v1.csv`

Use this file to analyze results by representation.

Use it to:

- Compare `price_z` and `ret_1d`.
- Explain how z-normalized price shape and return sequences affect lower-bound behavior.

### `outputs/case_study_manifest_v1.csv`

Use this file to select examples for the final report and slides.

Use it to:

- Select queries where lower bounds work well and match the `full_dtw` top-1 result.
- Join with `data/windows_v1.csv` to plot query and candidate windows.

### `data/data_manifest_v1.csv`

Use this file to inspect dataset coverage by ticker and market.

Important columns:

- `ticker`
- `market`
- `min_date`
- `max_date`
- `n_rows_raw`
- `n_rows_valid`
- `status`

Use it to:

- Confirm that all 20 stocks have `status = ok`.
- Compare the number of trading days between US and TH stocks.
- Explain that market-calendar mismatch is handled during data cleaning.

### `data/windows_v1.csv`

Use this file when the analysis needs the actual time-series values or window metadata.

Important columns:

- `window_id`
- `ticker`
- `market`
- `representation`
- `window_length`
- `split_role`
- `start_date`
- `end_date`
- `start_idx`
- `end_idx`
- `series_json`

Use it to:

- Plot a query window.
- Plot a retrieved candidate window.
- Check ticker and overlap metadata.
- Map query/candidate windows to market groups such as US and TH.

## Market Coverage Analysis

The current dataset contains 10 US stocks and 10 Thai stocks. The analysis can add a robustness view by joining `query_results_v1.csv` with `data/windows_v1.csv` using `query_window_id = window_id`, then grouping metrics by the query market.

Useful questions:

- Do US and Thai queries have different pruning rates?
- Is `price_z` more stable across markets than `ret_1d`?
- How does lower-bound runtime change after expanding the candidate pool to 20 stocks?
- Do Thai-stock case studies show patterns that differ from US-stock examples?

## Recommended Figures

- Bar chart: average pruning rate by method
- Bar chart: efficiency score by method
- Line or bar chart: runtime by window length
- Grouped chart: `price_z` vs `ret_1d`
- Grouped chart: US vs TH query market
- Scatter plot: lower-bound tightness vs pruning rate
- Grouped bar chart: fastest method by wall-clock runtime
- Stacked or grouped bar chart: query-level runtime winner counts
- Case-study plot: query series vs top candidate

## Interpretation Notes

- `top1_same_as_full_dtw = 1` means the lower-bound method returns the same top-1 as the baseline.
- `topk_overlap_with_full_dtw = 1` means the top-k set fully matches the baseline.
- Higher `pruning_rate` means fewer DTW computations.
- Higher `lb_tightness_mean` means the lower bound is closer to the true DTW distance.
- Higher `efficiency_score` means the method gets more pruning per unit of lower-bound runtime.
- If pruning is high but runtime does not improve, the lower-bound computation may be too expensive for this dataset size.
- `speedup_fastest_mean_vs_full_dtw > 1` means the fastest method is faster than the baseline on average.
- `speedup_best_lb_mean_vs_full_dtw < 1` means the fastest lower-bound method is still slower than `full_dtw`, even if it prunes candidates.
- `fastest_method_by_mean` and `fastest_method_by_median` can differ when cold-start effects or runtime outliers are present.

## Cautions

- Do not interpret the results as trading performance.
- Do not compare this directly with forecasting models.
- Do not change the main output schema to add diagnostics.
- If a diagnostic is added, write it separately, for example `outputs/diagnostics/lb_keogh_one_way_vs_two_way_v1.csv`.

## Experimental Extension: LB_New

`src/lb_extension_experiment.py` writes analysis-only outputs to:

- `outputs/extensions/lb_new_query_results_v1.csv`
- `outputs/extensions/lb_new_summary_v1.csv`

The consolidated comparison table is built by `src/build_extension_comparison.py`, which writes:

- `outputs/extensions/extension_method_comparison_v1.csv`

Use these files to test whether a slightly tighter lower bound is worth the additional runtime overhead. On the 50-query-per-group sample, `lb_new` prunes slightly more than `lb_keogh` on the same queries, but it spends more time in lower-bound computation. This makes it useful as an appendix result supporting the paper's point that tightness and pruning must be interpreted together with runtime.

## Experimental Extension: LB_Keogh Early Abandoning

`src/lb_keogh_ea_experiment.py` writes analysis-only outputs to:

- `outputs/extensions/lb_keogh_ea_query_results_v1.csv`
- `outputs/extensions/lb_keogh_ea_summary_v1.csv`

This extension uses the paper's ideas of cascading lower bounds and early abandoning on-the-fly. It uses `LB_Kim` as a cheap cascade to order/prune candidates before computing `LB_Keogh`, and it stops LB_Keogh computation once the partial lower-bound distance exceeds the current top-k cutoff. All pruning still relies on valid lower bounds, so the top-k should match `full_dtw`.

On the 50-query-per-group sample, `lb_keogh_ea` is more useful for analysis than `lb_new`: top-k agreement remains `1.0`, pruning stays close to `lb_keogh`, and on `price_z` long windows (L40/L60) average runtime drops from about `23–33 ms` for `lb_keogh` to about `6–8 ms` (~4x faster). Note: the price_z L20 figure (103.92 ms) includes numba JIT cold-start; subsequent groups reflect the method's actual performance. This is good evidence that optimizing how a lower bound is used can be more valuable than adding a tighter but more expensive lower bound.
