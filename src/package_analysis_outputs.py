"""Package generated CSVs for the analysis team.

Generated data/evaluation CSVs are intentionally ignored by Git, so sending only
the GitHub repository is not enough for the analysis stage. This script creates
a zip artifact containing the CSVs that analysis needs, plus a short README
inside the package.
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile


DEFAULT_PACKAGE_PATH = Path("artifacts/analysis_package_v1.zip")

REQUIRED_FILES = [
    Path("outputs/method_summary_v1.csv"),
    Path("outputs/query_results_v1.csv"),
    Path("outputs/window_length_summary_v1.csv"),
    Path("outputs/representation_summary_v1.csv"),
    Path("outputs/case_study_manifest_v1.csv"),
    Path("outputs/analysis/runtime_tradeoff_summary_v1.csv"),
    Path("outputs/analysis/query_runtime_winner_counts_v1.csv"),
    Path("outputs/extensions/extension_method_comparison_v1.csv"),
    Path("outputs/extensions/lb_new_summary_v1.csv"),
    Path("outputs/extensions/lb_keogh_ea_summary_v1.csv"),
    Path("data/data_manifest_v1.csv"),
    Path("data/window_manifest_v1.csv"),
    Path("data/windows_v1.csv"),
    Path("data/prices_features_v1.csv"),
    Path("reports/th/00_analysis_start_here.md"),
    Path("reports/en/00_analysis_start_here.md"),
    Path("reports/th/06_actual_run_analysis.md"),
    Path("reports/th/07_results_usage_and_use_cases.md"),
    Path("reports/en/07_results_usage_and_use_cases.md"),
]

OPTIONAL_EXTENSION_DETAIL_FILES = [
    Path("outputs/extensions/lb_new_query_results_v1.csv"),
    Path("outputs/extensions/lb_keogh_ea_query_results_v1.csv"),
]

OPTIONAL_RAW_FILES = [
    Path("data/prices_raw_v1.csv"),
]

OPTIONAL_FIGURE_FILES = [
    Path("reports/figures/fig_runtime_by_method.png"),
    Path("reports/figures/fig_pruning_by_method.png"),
    Path("reports/figures/fig_tightness_by_method.png"),
    Path("reports/figures/fig_efficiency_score.png"),
    Path("reports/figures/fig_extensions_runtime.png"),
    Path("reports/figures/fig_query_winners.png"),
    Path("reports/figures/fig_performance_grid_price_z.png"),
    Path("reports/figures/fig_performance_grid_ret_1d.png"),
    Path("reports/figures/fig_speedup_vs_fulldtw.png"),
]

OPTIONAL_V2_DOC_FILES = [
    Path("reports/th/08_chart_anomaly_explanation.md"),
    Path("reports/th/09_v2_timing_methodology.md"),
]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create a zip package of generated CSV outputs for analysis."
    )
    parser.add_argument(
        "--output",
        default=str(DEFAULT_PACKAGE_PATH),
        help="Zip path to create. Default: artifacts/analysis_package_v1.zip",
    )
    parser.add_argument(
        "--include-extension-details",
        action="store_true",
        help="Include per-query extension detail CSVs. Summaries are always included.",
    )
    parser.add_argument(
        "--include-raw",
        action="store_true",
        help="Include data/prices_raw_v1.csv. Usually not needed for analysis.",
    )
    parser.add_argument(
        "--include-figures",
        action="store_true",
        help="Include PNG figures under reports/figures/ and v2 docs under reports/th/.",
    )
    return parser.parse_args()


def package_readme(included_files: list[Path]) -> str:
    file_list = "\n".join(f"- `{path.as_posix()}`" for path in included_files)
    created_at = datetime.now().isoformat(timespec="seconds")
    return f"""# Analysis CSV Package

Created at: {created_at}

This zip contains generated CSV artifacts for the analysis stage. These files
are intentionally not committed to Git because they are reproducible outputs.

Start here:

- Thai: `reports/th/00_analysis_start_here.md`
- English: `reports/en/00_analysis_start_here.md`

Use the GitHub repository for source code, schemas, and full documentation. Use
this zip for the generated data and result CSVs.

Included files:

{file_list}
"""


def validate_files(paths: list[Path]) -> None:
    missing = [str(path) for path in paths if not path.exists()]
    if missing:
        missing_text = "\n".join(f"- {path}" for path in missing)
        raise FileNotFoundError(
            "Cannot create analysis package because required files are missing:\n"
            f"{missing_text}\n\n"
            "Run the pipeline commands in README.md first."
        )


def main() -> None:
    args = parse_args()
    output_path = Path(args.output)

    included_files = list(REQUIRED_FILES)
    if args.include_extension_details:
        included_files.extend(OPTIONAL_EXTENSION_DETAIL_FILES)
    if args.include_raw:
        included_files.extend(OPTIONAL_RAW_FILES)
    if args.include_figures:
        included_files.extend(path for path in OPTIONAL_FIGURE_FILES if path.exists())
        included_files.extend(path for path in OPTIONAL_V2_DOC_FILES if path.exists())

    validate_files(included_files)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists():
        output_path.unlink()

    with ZipFile(output_path, mode="w", compression=ZIP_DEFLATED, compresslevel=9) as zf:
        for path in included_files:
            zf.write(path, arcname=path.as_posix())
        zf.writestr("README_ANALYSIS_PACKAGE.md", package_readme(included_files))

    size_mb = output_path.stat().st_size / (1024 * 1024)
    print(f"Wrote {output_path} ({size_mb:.2f} MB)")


if __name__ == "__main__":
    main()
