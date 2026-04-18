# Comparing Lower Bounds for DTW Stock Time-Series Search

This repository contains a reproducible research project for comparing lower-bound methods in Dynamic Time Warping (DTW) similarity search over stock time-series windows. The current dataset contains 20 US/Thai stocks from Yahoo Finance.

The project evaluates whether lower bounds can reduce expensive DTW computations while keeping retrieval behavior identical to the `full_dtw` baseline for top-k retrieval. The v1 scope is intentionally locked to `lb_kim`, `lb_keogh`, `price_z`, `ret_1d`, and the project-specific `efficiency_score`.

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
- schema contracts and CSV template files in `schemas/`
- project planning documents in `docs/`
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

Run the analysis-only LB_New extension:

```powershell
python src/lb_extension_experiment.py
```

Run the analysis-only LB_Keogh early-abandoning extension:

```powershell
python src/lb_keogh_ea_experiment.py
```

Run the analysis-only runtime tradeoff summary:

```powershell
python src/runtime_tradeoff_analysis.py
```

Build the consolidated extension comparison CSV (joins the main and paper-extension summaries):

```powershell
python src/build_extension_comparison.py
```

Validate the generated artifacts:

```powershell
python -m py_compile src/data_pipeline.py src/evaluation_pipeline.py src/validate_data_outputs.py src/lb_extension_experiment.py src/lb_keogh_ea_experiment.py src/runtime_tradeoff_analysis.py src/build_extension_comparison.py src/package_analysis_outputs.py
python src/validate_data_outputs.py
```

For a faster smoke test of the evaluation stage:

```powershell
python src/evaluation_pipeline.py --query-limit-per-group 1 --output-dir outputs_smoke
```

## Analysis Handoff

For the analysis team, read only this file first:

- `reports/th/00_analysis_start_here.md`
- `reports/en/00_analysis_start_here.md`

Generated CSV outputs are ignored by Git, so sending only the GitHub repository
does not send the result data. Create a zip package for the analysis team with:

```powershell
python src/package_analysis_outputs.py
```

Send both:

- the GitHub repository link
- `artifacts/analysis_package_v1.zip`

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

The paper-inspired extension scripts write:

- `outputs/extensions/lb_new_query_results_v1.csv`
- `outputs/extensions/lb_new_summary_v1.csv`
- `outputs/extensions/lb_keogh_ea_query_results_v1.csv`
- `outputs/extensions/lb_keogh_ea_summary_v1.csv`
- `outputs/extensions/extension_method_comparison_v1.csv`

The analysis-only runtime script writes:

- `outputs/analysis/runtime_tradeoff_summary_v1.csv`
- `outputs/analysis/query_runtime_winner_counts_v1.csv`

The analysis packaging script writes:

- `artifacts/analysis_package_v1.zip`

The authoritative schema list is maintained in `schemas/data_output_schema_templates.md` and the corresponding `schemas/*_template.csv` files.

## Project Structure

```text
.
|-- src/
|   |-- build_extension_comparison.py
|   |-- data_pipeline.py
|   |-- evaluation_pipeline.py
|   |-- lb_extension_experiment.py
|   |-- lb_keogh_ea_experiment.py
|   |-- package_analysis_outputs.py
|   |-- runtime_tradeoff_analysis.py
|   `-- validate_data_outputs.py
|-- reports/
|   |-- en/
|   `-- th/
|-- schemas/
|   |-- data_output_schema_templates.md
|   `-- *_template.csv
|-- docs/
|   |-- PRD_v2.md
|   |-- Plan_v2.md
|   `-- starter_readme.md
|-- references/
|   `-- README.md
|-- data/
|   `-- README.md
|-- outputs/
|   |-- README.md
|   |-- analysis/
|   |   `-- README.md
|   `-- extensions/
|       `-- README.md
|-- artifacts/
|   `-- README.md
|-- config.yaml
`-- requirements.txt
```

## Documentation

Thai:

- `reports/th/00_analysis_start_here.md`
- `reports/th/01_project_overview.md`
- `reports/th/02_project_pipeline.md`
- `reports/th/03_analysis_guide.md`
- `reports/th/04_theory_and_paper.md`
- `reports/th/05_analysis_handoff.md`
- `reports/th/06_actual_run_analysis.md`
- `reports/th/07_results_usage_and_use_cases.md`

English:

- `reports/en/00_analysis_start_here.md`
- `reports/en/01_project_overview.md`
- `reports/en/02_project_pipeline.md`
- `reports/en/03_analysis_guide.md`
- `reports/en/04_theory_and_paper.md`
- `reports/en/05_analysis_handoff.md`
- `reports/en/07_results_usage_and_use_cases.md`

## Reproducibility Notes

Yahoo Finance data can change due to corrections, delistings, adjusted historical records, or API availability. For exact archival runs, keep generated CSVs outside Git and record the run date, dependency versions, and command-line arguments used.

Before changing pipeline behavior, read:

1. `docs/PRD_v2.md`
2. `docs/Plan_v2.md`
3. `config.yaml`
4. `schemas/data_output_schema_templates.md`
5. `docs/starter_readme.md`
6. `AGENTS.md`

Do not change CSV schemas unless the matching templates are updated in the same change.
