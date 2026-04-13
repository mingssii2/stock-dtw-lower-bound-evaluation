# Comparing Lower Bounds for DTW Stock Time-Series Search

This repository contains a reproducible research project for comparing lower-bound methods in Dynamic Time Warping (DTW) similarity search over stock time-series windows.

The project evaluates whether lower bounds can reduce expensive DTW computations while keeping retrieval behavior close to the `full_dtw` baseline. The v1 scope is intentionally locked to `lb_kim`, `lb_keogh`, `price_z`, `ret_1d`, and the project-specific `efficiency_score`.

## Research Scope

- Task: similarity search over rolling stock windows
- Data source: Yahoo Finance through `yfinance`
- Primary representation: `price_z`
- Secondary representation: `ret_1d`
- Baseline: constrained `full_dtw`
- Lower bounds: `lb_kim`, cascaded two-way `lb_keogh`
- Main originality metric: `efficiency_score`
- Trivial-match filtering: exclude exact self-match and same-ticker windows overlapping the query by more than 50% of the window length

This is not a forecasting or trading system.

## Repository Policy

Generated datasets and evaluation outputs are intentionally excluded from Git. They can be rebuilt from the tracked source code, templates, and configuration.

Tracked:

- source code in `src/`
- project configuration in `config.yaml`
- schema templates and CSV template files
- project planning documents
- Thai and English report drafts in `reports/`

Ignored:

- generated `data/*.csv`
- generated `outputs/`
- local PDFs, papers, exports, logs, environments, and caches

## Quick Start

Create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Run the data pipeline:

```powershell
python src/data_pipeline.py
```

Validate generated data outputs:

```powershell
python src/validate_data_outputs.py
```

Run the full evaluation pipeline:

```powershell
python src/evaluation_pipeline.py
```

For a faster smoke test of the evaluation stage:

```powershell
python src/evaluation_pipeline.py --query-limit-per-group 1 --output-dir outputs_smoke
```

## Expected Generated Files

The data pipeline writes:

- `data/prices_raw_v1.csv`
- `data/prices_features_v1.csv`
- `data/windows_v1.csv`
- `data/data_manifest_v1.csv`
- `data/window_manifest_v1.csv`

The evaluation pipeline writes:

- `outputs/query_results_v1.csv`
- `outputs/method_summary_v1.csv`
- `outputs/window_length_summary_v1.csv`
- `outputs/representation_summary_v1.csv`
- `outputs/case_study_manifest_v1.csv`

The authoritative schema list is maintained in `data_output_schema_templates.md` and the corresponding `*_template.csv` files.

## Project Structure

```text
.
|-- src/
|   |-- data_pipeline.py
|   |-- evaluation_pipeline.py
|   `-- validate_data_outputs.py
|-- reports/
|   |-- en/
|   `-- th/
|-- config.yaml
|-- PRD_v2.md
|-- Plan_v2.md
|-- data_output_schema_templates.md
`-- *_template.csv
```

## Documentation

Thai:

- `reports/th/01_project_overview.md`
- `reports/th/02_project_pipeline.md`
- `reports/th/03_analysis_guide.md`
- `reports/th/04_theory_and_paper.md`

English:

- `reports/en/01_project_overview.md`
- `reports/en/02_project_pipeline.md`
- `reports/en/03_analysis_guide.md`
- `reports/en/04_theory_and_paper.md`

## Reproducibility Notes

Yahoo Finance data can change due to corrections, delistings, adjusted historical records, or API availability. For exact archival runs, keep generated CSVs outside Git and record the run date, dependency versions, and command-line arguments used.

Before changing pipeline behavior, read:

1. `PRD_v2.md`
2. `Plan_v2.md`
3. `config.yaml`
4. `data_output_schema_templates.md`
5. `starter_readme.md`
6. `AGENTS.md`

Do not change CSV schemas unless the matching templates are updated in the same change.
