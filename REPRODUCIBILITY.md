# Reproducibility Guide

This project is designed so the Git repository contains the research logic, schema contracts, and documentation, while generated datasets and experiment outputs are rebuilt locally.

## Environment

Recommended baseline:

- Python 3.10 or newer
- Dependencies installed from `requirements.txt`
- PowerShell on Windows, or an equivalent shell with the same Python commands

Setup:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

## Locked Configuration

The v1 experiment is controlled by `config.yaml` and project documents:

- primary representation: `price_z`
- secondary representation: `ret_1d`
- baseline method: `full_dtw`
- lower bounds: `lb_kim`, `lb_keogh`
- window lengths: `20`, `40`, `60`
- trivial-match overlap threshold: `0.50`

## Full Rebuild

Run the data pipeline:

```powershell
python src/data_pipeline.py
```

Validate the generated data:

```powershell
python src/validate_data_outputs.py
```

Run the evaluation:

```powershell
python src/evaluation_pipeline.py
```

Run the paper-inspired analysis extensions:

```powershell
python src/lb_extension_experiment.py
python src/lb_keogh_ea_experiment.py
```

## Smoke Test

For a short validation of the evaluation path:

```powershell
python src/evaluation_pipeline.py --query-limit-per-group 1 --output-dir outputs_smoke
```

`outputs_smoke/` is ignored by Git.

## Artifact Policy

Generated CSVs are not tracked in Git:

- `data/*.csv`
- `outputs/`
- `outputs_*/`

The repository keeps README files in `data/`, `outputs/`, and `outputs/extensions/` so the generated artifact layout remains visible on GitHub.

This avoids committing large, time-sensitive, or API-derived artifacts. If a run must be archived, store the generated CSVs in external storage and record:

- run date and time
- Python version
- `pip freeze`
- exact commands
- any ticker/date overrides

## Schema Control

The schema contract is defined by `schemas/data_output_schema_templates.md` and the `schemas/*_template.csv` files. Any schema change must update the relevant template and documentation in the same change.
