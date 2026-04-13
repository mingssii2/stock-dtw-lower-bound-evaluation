# Outputs Directory

This directory is the default output location for generated evaluation CSVs.

The CSV files are intentionally ignored by Git because they are generated artifacts and can be rebuilt from the tracked source code, templates, and configuration.

Rebuild the main evaluation outputs with:

```powershell
python src/evaluation_pipeline.py
```

Expected generated files:

- `query_results_v1.csv`
- `method_summary_v1.csv`
- `window_length_summary_v1.csv`
- `representation_summary_v1.csv`
- `case_study_manifest_v1.csv`

Paper-inspired extension outputs are written under `outputs/extensions/`.

Runtime tradeoff analysis outputs are written under `outputs/analysis/` with:

```powershell
python src/runtime_tradeoff_analysis.py
```
