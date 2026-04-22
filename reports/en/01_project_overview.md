# Project Overview

## Title and Goal

This project is titled **Comparing the Effectiveness of Lower Bound Methods for Similarity Search in Stock Time Series**. The goal is to evaluate how much DTW lower-bound methods reduce Dynamic Time Warping computations in stock time-series similarity search while preserving the retrieval results of the `full_dtw` baseline.

This is not a forecasting, trading, or deep-learning project. The focus is the trade-off among retrieval correctness, pruning power, lower-bound tightness, and runtime.

## Research Questions

1. How many DTW computations can lower bounds (LB_Kim, LB_Keogh) prune on real stock-market data?
2. Does pruning still preserve top-1 and top-k agreement with `full_dtw`?
3. Which method is most cost-effective once both pruning power and computation cost are considered?
4. How do results change across representations (`price_z` vs `ret_1d`) and window lengths (20/40/60)?
5. Do results remain consistent when the dataset covers both US and TH markets?
6. Do the paper-inspired extensions (LB_New, LB_Keogh EA) yield real improvements that justify the added complexity?

## Theoretical Background

- **Dynamic Time Warping (DTW)**: an elastic distance that can stretch the time axis, useful for comparing series whose start and end are not perfectly aligned.
- **Sakoe–Chiba band**: constrains the warping path to within `w` cells of the diagonal, reducing complexity from O(n²) to O(nw) and enabling practical lower bounds.
- **LB_Kim (endpoints)**: uses min/max at the series endpoints as a cheap bound — very fast but loose.
- **LB_Keogh (envelope)**: builds upper/lower envelopes from the query and measures how far candidate points fall outside — tighter than LB_Kim, prunes more.
- **Two-way cascade**: because LB_Keogh is asymmetric, both `LB(Q→C)` and `LB(C→Q)` are computed and the max is used, giving a tighter bound.
- **Z-normalization**: transforms each window to mean=0, std=1 so that DTW compares shape rather than scale.
- **Trivial-match filter**: excludes self-matches and same-ticker windows overlapping the query by more than 50%, preventing trivial matches from dominating top-k.

## v1 Scope

- The only data source is Yahoo Finance through `yfinance`.
- The current ticker universe contains 20 stocks: 10 US stocks and 10 Thai stocks.
- Daily data is downloaded with `auto_adjust=False`.
- Adjusted close is stored as `adj_close` (the base series).
- The primary representation is `price_z` (z-normalized adjusted close per window).
- The secondary representation is `ret_1d` (1-day log returns, rolled into windows).
- Window lengths are `20`, `40`, and `60` trading days.
- The baseline is `full_dtw` (constrained, Sakoe–Chiba radius = 10% of window length).
- The lower bounds are `lb_kim` and `lb_keogh` (cascaded two-way).
- The main originality metric is `efficiency_score = avg_pruning_rate / max(avg_lb_runtime_ms, 1e-12)`.
- Current main-run size: 500 queries per group × 6 groups (representation × length) = 3,000 queries.
- Appendix extension size: matched subset of 50 queries per group × 6 groups = 300 queries.
- Paper-inspired extensions (analysis-only, kept separate from main v1): `lb_new` (row-minimum within band), `lb_keogh_ea` (LB_Kim cascade + LB_Keogh with early abandoning).

## Current Dataset

The current outputs use real stock data from `yfinance` for 20 tickers across 2 markets:

US:

`AAPL`, `AMZN`, `GOOGL`, `JNJ`, `JPM`, `META`, `MSFT`, `NVDA`, `PG`, `XOM`

TH:

`PTT.BK`, `PTTEP.BK`, `AOT.BK`, `CPALL.BK`, `ADVANC.BK`, `KBANK.BK`, `BBL.BK`, `BDMS.BK`, `SCC.BK`, `DELTA.BK`

The current date range is `2021-04-12` to `2026-04-10`. The raw price output contains `24,670` rows, and the generated rolling-window output contains `143,280` rows.

## Workflow Summary

1. **Data pipeline** (`src/data_pipeline.py`):
   - Downloads prices from `yfinance` per ticker.
   - Cleans: checks missing/zero values, sorts by date, adds `ret_1d` and z-normalized per-window features.
   - Rolling windows: step = 1 day for L = 20/40/60.
   - Writes ticker-level (`data_manifest_v1.csv`) and window-level (`window_manifest_v1.csv`) manifests.

2. **Validation** (`src/validate_data_outputs.py`):
   - Checks schemas against templates in `schemas/`.
   - Checks invariants (z-score properties, date ordering, no duplicates).

3. **Evaluation pipeline** (`src/evaluation_pipeline.py`):
   - Evaluates all available query windows per group in the current run (`500` per group, `3,000` total), unless a CLI query limit is provided.
   - For each query: runs `full_dtw` (baseline), `lb_kim` + DTW on residuals, `lb_keogh_cascade` + DTW on residuals.
   - Applies trivial-match filter.
   - Computes top-k.
   - Measures runtime, pruning rate, LB tightness, top-1/top-k agreement.
   - Aggregates into `method_summary`, `window_length_summary`, `representation_summary`.
   - Auto-selects case studies into `case_study_manifest_v1.csv`.

4. **Extensions** (analysis-only):
   - `src/lb_extension_experiment.py`: runs `lb_new` on a smaller appendix subset.
   - `src/lb_keogh_ea_experiment.py`: runs `lb_keogh_ea` on the same appendix subset.
   - `src/build_extension_comparison.py`: rebuilds a fair joined table by aligning the main methods to that matched subset before comparison.
   - `src/runtime_tradeoff_analysis.py`: creates `runtime_tradeoff_summary` and `query_runtime_winner_counts`.

5. **Packaging**: `src/package_analysis_outputs.py` zips all deliverables for the analysis team.

## Configuration

`config.yaml` locks all parameters:
- `tickers` (US + TH)
- `start_date`, `end_date`
- `representations`, `window_lengths`
- `dtw_band_fraction = 0.1` (10% Sakoe–Chiba radius)
- `top_k = 5`
- Main evaluation currently uses all available query windows; appendix extension scripts default to a 50-query matched subset for practical runtime.

## Main Files

- `src/data_pipeline.py`: downloads, cleans, engineers features, builds windows, writes manifests
- `src/validate_data_outputs.py`: validates data schemas and invariants
- `src/evaluation_pipeline.py`: runs DTW, lower-bound screening, metrics, summaries, case-study selection
- `src/lb_extension_experiment.py`, `src/lb_keogh_ea_experiment.py`: paper-inspired extensions
- `src/build_extension_comparison.py`: consolidates main + extension summaries
- `src/runtime_tradeoff_analysis.py`: runtime-focused analytics
- `src/package_analysis_outputs.py`: builds the analysis-team zip
- `data/`: outputs from the data pipeline
- `outputs/`: outputs from the evaluation pipeline
- `outputs/extensions/`: outputs from the paper extensions
- `outputs/analysis/`: runtime tradeoff outputs
- `reports/th/`, `reports/en/`: bilingual documentation
- `schemas/`: template CSVs that lock the output schema

## Key Outputs

Data outputs:

- `data/prices_raw_v1.csv`
- `data/prices_features_v1.csv`
- `data/windows_v1.csv`
- `data/data_manifest_v1.csv`
- `data/window_manifest_v1.csv`

Evaluation outputs:

- `outputs/query_results_v1.csv`
- `outputs/method_summary_v1.csv`
- `outputs/window_length_summary_v1.csv`
- `outputs/representation_summary_v1.csv`
- `outputs/case_study_manifest_v1.csv`

Analysis outputs:

- `outputs/analysis/runtime_tradeoff_summary_v1.csv`
- `outputs/analysis/query_runtime_winner_counts_v1.csv`

Extension outputs (appendix-only):

- `outputs/extensions/lb_new_query_results_v1.csv`
- `outputs/extensions/lb_new_summary_v1.csv`
- `outputs/extensions/lb_keogh_ea_query_results_v1.csv`
- `outputs/extensions/lb_keogh_ea_summary_v1.csv`
- `outputs/extensions/extension_method_comparison_v1.csv`

## Main Result Pattern

The current main run shows that both lower-bound methods preserve top-1 and top-k agreement with `full_dtw` for all 3,000 main-evaluation queries (`avg_top1_agreement = 1.0`, `avg_topk_overlap = 1.0`). On average, `lb_keogh` prunes more candidates than `lb_kim`, but it has higher lower-bound runtime. `lb_kim` is looser but cheaper. The final interpretation should therefore compare pruning rate, runtime, bound tightness, and `efficiency_score` together. Adding Thai stocks improves dataset robustness and enables cross-market analysis without changing the main algorithms or schemas.

**Actual runtime numbers**: see the freshly regenerated `outputs/method_summary_v1.csv`. Runtime depends on hardware and run date (see `reports/th/06_actual_run_analysis.md` for a 2026-04-18 snapshot with the AMZN case study).

## Known Limitations

- **Dataset size**: 20 tickers × 5 years may be too small to extrapolate to a large portfolio.
- **Yahoo Finance**: corporate actions can trigger retroactive adjustments, so a fully reproducible run requires snapshotting `prices_raw_v1.csv`.
- **Runtime dependence**: millisecond numbers depend on machine, numba version, and concurrent load. Comparisons among methods within the same run are more meaningful than absolute numbers.
- **Similarity ≠ predictive value**: a past window looking similar does not imply the future will follow. Use for pattern discovery only.
- **No transaction-cost or liquidity modeling**: this is not a trading system.
