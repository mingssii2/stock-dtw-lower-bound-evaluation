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
- Case-study plot: query series vs top candidate

## Interpretation Notes

- `top1_same_as_full_dtw = 1` means the lower-bound method returns the same top-1 as the baseline.
- `topk_overlap_with_full_dtw = 1` means the top-k set fully matches the baseline.
- Higher `pruning_rate` means fewer DTW computations.
- Higher `lb_tightness_mean` means the lower bound is closer to the true DTW distance.
- Higher `efficiency_score` means the method gets more pruning per unit of lower-bound runtime.
- If pruning is high but runtime does not improve, the lower-bound computation may be too expensive for this dataset size.

## Cautions

- Do not interpret the results as trading performance.
- Do not compare this directly with forecasting models.
- Do not change the main output schema to add diagnostics.
- If a diagnostic is added, write it separately, for example `outputs/diagnostics/lb_keogh_one_way_vs_two_way_v1.csv`.
