# Analysis Handoff

This is an additional handoff document for the analysis team.

For the fastest start, read only this file first:

- `reports/en/00_analysis_start_here.md`

CSV outputs are not stored directly in GitHub. Receive them from
`artifacts/analysis_package_v1.zip`, created with:

```powershell
python src/package_analysis_outputs.py
```

## Current State

- The current dataset contains 20 stocks: 10 US stocks and 10 Thai stocks.
- The only data source is `yfinance`.
- Main v1 methods are `full_dtw`, `lb_kim`, and `lb_keogh`.
- Paper-inspired extensions are `lb_new` and `lb_keogh_ea`.
- Main CSV schemas remain locked to the existing templates.
- Extension outputs are separated under `outputs/extensions/` and are not part of the locked v1 schema.
- Runtime tradeoff outputs are separated under `outputs/analysis/` for fastest-overall-method analysis.

## Main Analysis Inputs

Main v1 outputs:

- `outputs/method_summary_v1.csv`: primary result table for the report
- `outputs/query_results_v1.csv`: query-level details for distributions, outliers, and case studies
- `outputs/window_length_summary_v1.csv`: window-length comparison
- `outputs/representation_summary_v1.csv`: `price_z` vs `ret_1d` comparison
- `outputs/case_study_manifest_v1.csv`: selected queries for case studies

Runtime analysis outputs:

- `outputs/analysis/runtime_tradeoff_summary_v1.csv`: fastest overall method and speedup versus `full_dtw`
- `outputs/analysis/query_runtime_winner_counts_v1.csv`: query-level runtime winner counts

Data outputs:

- `data/data_manifest_v1.csv`: coverage for all 20 tickers
- `data/window_manifest_v1.csv`: query/candidate window counts
- `data/windows_v1.csv`: metadata joins and `series_json` plotting
- `data/prices_features_v1.csv`: adjusted-close and return plots

Extension outputs:

- `outputs/extensions/extension_method_comparison_v1.csv`: comparison of main methods and extensions on the same query sample
- `outputs/extensions/lb_new_summary_v1.csv`: `LB_New` summary
- `outputs/extensions/lb_keogh_ea_summary_v1.csv`: `LB_Keogh EA` summary

## Analysis Priority

1. Summarize the main result from `method_summary_v1.csv`.
2. Compare `price_z` and `ret_1d`.
3. Compare window lengths `20`, `40`, and `60`.
4. Add market coverage analysis: US vs TH by joining `query_results_v1.csv` with `data/windows_v1.csv`.
5. Add fastest-overall analysis from `outputs/analysis/`.
6. Use `extension_method_comparison_v1.csv` as an appendix for paper-inspired improvements.
7. Select case studies from `case_study_manifest_v1.csv`.

## Recommended Figures

- Average pruning rate by method
- Average runtime by method
- Efficiency score by method/window length
- `price_z` vs `ret_1d` grouped bars
- US vs TH query-market comparison
- Fastest method overall by representation/window length
- Query-level runtime winner counts
- Extension comparison: `lb_keogh` vs `lb_new` vs `lb_keogh_ea`
- Case-study line plot: query window vs best retrieved candidate

## Key Interpretation

Main v1:

- `lb_keogh` prunes more than `lb_kim`.
- `lb_kim` is cheaper but looser.
- Top-1/top-k agreement with `full_dtw` remains `1.0`.
- Fastest overall should be read from `outputs/analysis/` because higher pruning does not always mean faster wall-clock runtime.

Paper extension:

- `LB_New` is slightly tighter and prunes slightly more, but has higher lower-bound runtime.
- `LB_Keogh EA` is the extension to emphasize because it greatly reduces runtime versus `lb_keogh` on the same sample while preserving top-k agreement.

## Commands

```powershell
python src/data_pipeline.py
python src/validate_data_outputs.py
python src/evaluation_pipeline.py
python src/lb_extension_experiment.py
python src/lb_keogh_ea_experiment.py
python src/runtime_tradeoff_analysis.py
python src/build_extension_comparison.py
```
