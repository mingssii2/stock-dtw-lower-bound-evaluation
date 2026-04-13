# Full Project Pipeline

This document describes the end-to-end pipeline in three stages: data preprocessing, algorithm + evaluation, and analysis.

## 1. Data Preprocessing

Main script:

```powershell
python src/data_pipeline.py
```

Responsibilities:

- Download daily stock data from `yfinance`.
- Use `auto_adjust=False`.
- Store adjusted close as `adj_close`.
- Read the ticker universe from `config.yaml` with per-ticker market/currency metadata.
- Support a mixed US/Thai dataset without changing the CSV schemas.
- Clean and validate required columns.
- Create the `ret_1d` feature.
- Create rolling windows for `price_z` and `ret_1d`.
- Z-normalize `price_z` per window.
- Split windows into `candidate` and `query`.
- Write data and window manifests.

Inputs:

- `config.yaml`
- `schemas/prices_raw_template.csv`
- `schemas/prices_features_template.csv`
- `schemas/windows_template.csv`
- `schemas/data_manifest_template.csv`
- `schemas/window_manifest_template.csv`
- Yahoo Finance data through `yfinance`
- 20-ticker universe in `config.yaml`

Outputs:

- `data/prices_raw_v1.csv`
- `data/prices_features_v1.csv`
- `data/windows_v1.csv`
- `data/data_manifest_v1.csv`
- `data/window_manifest_v1.csv`

Validation:

- Fail if required columns are missing.
- Fail if output headers differ from the templates.
- Fail if any window has the wrong length.
- Fail if `series_json` cannot be parsed into a numeric array of the expected length.
- Drop raw rows with incomplete OHLCV/`adj_close` values to handle calendar mismatch when downloading multiple markets together.
- Fail if any ticker in the manifest does not have status `ok`.

## 2. Algorithm + Evaluation

Main script:

```powershell
python src/evaluation_pipeline.py
```

Responsibilities:

- Load `data/windows_v1.csv`.
- Validate the input schema against the template.
- Group windows by `(representation, window_length)`.
- Retrieve candidates for each query window.
- Use a global candidate pool within each representation/window-length group, so retrieval can cross both tickers and markets.
- Apply the trivial-match rule during retrieval.
- Run `full_dtw`, `lb_kim`, and `lb_keogh`.
- Compute query-level metrics.
- Aggregate summary tables.
- Select case-study queries.

Inputs:

- `data/windows_v1.csv`
- `schemas/query_results_template.csv`
- `schemas/method_summary_template.csv`
- `schemas/window_length_summary_template.csv`
- `schemas/representation_summary_template.csv`
- `schemas/case_study_manifest_template.csv`
- `config.yaml`

Outputs:

- `outputs/query_results_v1.csv`
- `outputs/method_summary_v1.csv`
- `outputs/window_length_summary_v1.csv`
- `outputs/representation_summary_v1.csv`
- `outputs/case_study_manifest_v1.csv`

Current output scale:

- `data/prices_raw_v1.csv`: `24,670` rows
- `data/windows_v1.csv`: `143,280` rows
- `outputs/query_results_v1.csv`: `9,000` rows

Retrieval rule:

- Exclude exact self-matches.
- Exclude same-ticker windows whose overlap with the query is greater than `0.50 * window_length`.
- Allow same-ticker windows that do not overlap or overlap within the threshold.

Distance methods:

- `full_dtw`: constrained DTW with Sakoe-Chiba radius `ceil(0.10 * window_length)`
- `lb_kim`: endpoint lower-bound screening followed by exact DTW for candidates that can still enter top-k
- `lb_keogh`: two-way LB_Keogh cascade using `max(LB_Keogh(candidate, query), LB_Keogh(query, candidate))`

Main metrics:

- `runtime_ms`
- `pruning_rate`
- `top1_same_as_full_dtw`
- `topk_overlap_with_full_dtw`
- `lb_tightness_mean`
- `efficiency_score`

## 3. Analysis

The analysis stage should not change the main schemas and should not rerun data ingestion unless validation requires it.

Runtime tradeoff helper script:

```powershell
python src/runtime_tradeoff_analysis.py
```

Main inputs:

- `outputs/method_summary_v1.csv`
- `outputs/window_length_summary_v1.csv`
- `outputs/representation_summary_v1.csv`
- `outputs/query_results_v1.csv`
- `outputs/case_study_manifest_v1.csv`
- `outputs/analysis/runtime_tradeoff_summary_v1.csv`
- `outputs/analysis/query_runtime_winner_counts_v1.csv`

Expected analysis outputs:

- Summary tables for the final report and slides
- Charts comparing runtime, pruning rate, efficiency score, and lower-bound tightness
- Tables identifying the fastest overall method and query-level runtime winners
- Case-study narratives for selected queries
- Conclusions about which lower bound works best for each representation and window length
- Market coverage discussion, such as US vs TH, using the `market` column from data/windows

Runtime tradeoff analysis:

- `runtime_tradeoff_summary_v1.csv` answers which method is fastest by wall-clock runtime for each representation/window length.
- `query_runtime_winner_counts_v1.csv` counts how often each method wins at the query level.
- Speedup greater than `1.0` means faster than `full_dtw`; speedup below `1.0` means slower than the baseline.
- This is analysis-only and separates "prunes many candidates" from "fastest overall".

Analysis-only diagnostic that can be added without changing the main schema:

- one-way vs two-way LB_Keogh diagnostic
- Measure how much the two-way cascade improves tightness and pruning over the one-way bound.
- Store the diagnostic output separately from the main v1 outputs.

Experimental lower-bound extension:

```powershell
python src/lb_extension_experiment.py
python src/lb_keogh_ea_experiment.py
```

These extensions evaluate paper-inspired ideas as analysis-only methods and write:

- `outputs/extensions/lb_new_query_results_v1.csv`
- `outputs/extensions/lb_new_summary_v1.csv`
- `outputs/extensions/lb_keogh_ea_query_results_v1.csv`
- `outputs/extensions/lb_keogh_ea_summary_v1.csv`

These files are not part of the locked v1 output schema and should only be used as an appendix or extension experiment.

## Readiness Commands

```powershell
python -m py_compile src/data_pipeline.py src/evaluation_pipeline.py src/validate_data_outputs.py src/runtime_tradeoff_analysis.py
python src/validate_data_outputs.py
python src/evaluation_pipeline.py --query-limit-per-group 2 --output-dir outputs_smoke
python src/evaluation_pipeline.py
python src/runtime_tradeoff_analysis.py
```
