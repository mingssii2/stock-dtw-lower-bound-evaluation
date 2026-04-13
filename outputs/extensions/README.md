# Extension Outputs

This directory is the default output location for analysis-only extension experiments inspired by the DTW lower-bound paper.

These files are intentionally ignored by Git and are not part of the locked v1 schema. They are intended for appendix analysis and method diagnostics.

Rebuild them with:

```powershell
python src/lb_extension_experiment.py
python src/lb_keogh_ea_experiment.py
```

Expected generated files:

- `lb_new_query_results_v1.csv`
- `lb_new_summary_v1.csv`
- `lb_keogh_ea_query_results_v1.csv`
- `lb_keogh_ea_summary_v1.csv`
- `extension_method_comparison_v1.csv`
