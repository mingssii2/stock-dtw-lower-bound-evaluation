# Analysis Start Here

This is the single file the analysis team should read first.

## What To Receive

The analysis team should receive two items:

1. This GitHub repository
2. A zip file named `analysis_package_v1.zip`

Reason: generated CSV outputs are ignored by Git. Sending only the GitHub repo
provides the source code and documentation, but not the actual result CSVs.

## How To Create The CSV Zip

From the machine that has the current generated outputs, run:

```powershell
python src/package_analysis_outputs.py
```

Created file:

```text
artifacts/analysis_package_v1.zip
```

Send this zip file to the analysis team together with the GitHub repository link.

To include per-query extension detail files:

```powershell
python src/package_analysis_outputs.py --include-extension-details
```

Usually `data/prices_raw_v1.csv` is not needed for analysis. The analysis stage
normally uses `prices_features_v1.csv`, `windows_v1.csv`, and the manifest files.

## Which Files To Open First

Start with these files from the zip:

1. `outputs/method_summary_v1.csv`
   - Main v1 result table
   - Use for summary tables and pruning/runtime/efficiency figures

2. `outputs/analysis/runtime_tradeoff_summary_v1.csv`
   - Identifies the fastest method by wall-clock runtime
   - Separates pruning rate from fastest overall performance

3. `outputs/analysis/query_runtime_winner_counts_v1.csv`
   - Counts which method wins runtime most often at the query level

4. `data/data_manifest_v1.csv`
   - Confirms the 20-stock US/Thai dataset coverage

5. `data/windows_v1.csv`
   - Use `series_json` for case-study plots
   - Join metadata such as ticker, market, representation, and window length

## Main Story To Tell

- `lb_keogh` prunes more and is tighter than `lb_kim`.
- Lower-bound methods preserve top-1/top-k agreement with `full_dtw`.
- `price_z` is more favorable for lower-bound pruning than `ret_1d`.
- `lb_keogh` is fastest overall for `price_z` window lengths 40 and 60.
- `ret_1d` is often still fastest with `full_dtw` because lower-bound overhead dominates.
- `efficiency_score` is not total runtime speedup; it measures pruning per lower-bound runtime.

## How To Use Extension Files

Files under `outputs/extensions/` are appendix material only:

- `LB_New`: shows that a tighter bound can prune slightly more but adds overhead.
- `LB_Keogh EA`: shows that early abandoning/cascading can greatly improve runtime while preserving exact top-k.

Do not mix extension outputs with the main v1 results unless the report clearly
labels them as supplemental experiments.

## Optional Extra Docs

Read these only when more detail is needed:

- Project overview: `reports/en/01_project_overview.md`
- Full pipeline: `reports/en/02_project_pipeline.md`
- Detailed analysis guide: `reports/en/03_analysis_guide.md`
- Theory and paper notes: `reports/en/04_theory_and_paper.md`
- Results usage and real-world use cases: `reports/en/07_results_usage_and_use_cases.md`

For starting analysis, this file is enough.
