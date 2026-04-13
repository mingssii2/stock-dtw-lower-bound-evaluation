# Data Directory

This directory is the default output location for generated v1 data CSVs.

The CSV files are intentionally ignored by Git because they are generated from Yahoo Finance data through the project pipeline and can be large or time-sensitive.

Rebuild them with:

```powershell
python src/data_pipeline.py
python src/validate_data_outputs.py
```

Expected generated files:

- `prices_raw_v1.csv`
- `prices_features_v1.csv`
- `windows_v1.csv`
- `data_manifest_v1.csv`
- `window_manifest_v1.csv`
