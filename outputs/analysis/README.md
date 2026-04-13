# Analysis Outputs

This directory is for generated analysis-only CSVs derived from the locked main
evaluation outputs.

Rebuild with:

```powershell
python src/runtime_tradeoff_analysis.py
```

Expected generated files:

- `runtime_tradeoff_summary_v1.csv`
- `query_runtime_winner_counts_v1.csv`

These files are not part of the locked v1 evaluation schema. They are intended
for final report and slide analysis of wall-clock runtime tradeoffs.
