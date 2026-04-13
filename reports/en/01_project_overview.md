# Project Overview

## Title and Goal

This project is titled **Comparing the Effectiveness of Lower Bound Methods for Similarity Search in Stock Time Series**. The goal is to evaluate how much DTW lower-bound methods reduce Dynamic Time Warping computations in stock time-series similarity search while preserving the retrieval results of the `full_dtw` baseline.

This is not a forecasting, trading, or deep-learning project. The focus is the trade-off among retrieval correctness, pruning power, lower-bound tightness, and runtime.

## v1 Scope

- The only data source is Yahoo Finance through `yfinance`.
- The current ticker universe contains 20 stocks: 10 US stocks and 10 Thai stocks.
- Daily data is downloaded with `auto_adjust=False`.
- Adjusted close is stored as `adj_close`.
- The primary representation is `price_z`.
- The secondary representation is `ret_1d`.
- Window lengths are `20`, `40`, and `60`.
- The baseline method is `full_dtw`.
- The lower-bound methods are `lb_kim` and `lb_keogh`.
- The main originality metric is `efficiency_score`.

## Current Dataset

The current outputs use real stock data from `yfinance` for 20 tickers across 2 markets:

US:

`AAPL`, `AMZN`, `GOOGL`, `JNJ`, `JPM`, `META`, `MSFT`, `NVDA`, `PG`, `XOM`

TH:

`PTT.BK`, `PTTEP.BK`, `AOT.BK`, `CPALL.BK`, `ADVANC.BK`, `KBANK.BK`, `BBL.BK`, `BDMS.BK`, `SCC.BK`, `DELTA.BK`

The current date range is `2021-04-12` to `2026-04-10`. The raw price output contains `24,670` rows, and the generated rolling-window output contains `143,280` rows.

## Main Files

- `src/data_pipeline.py`: downloads, cleans, engineers features, builds windows, and writes manifests
- `src/validate_data_outputs.py`: validates data schemas and invariants
- `src/evaluation_pipeline.py`: runs DTW, lower-bound screening, metrics, summaries, and case-study selection
- `data/`: outputs from the data pipeline
- `outputs/`: outputs from the evaluation pipeline
- `reports/th/`: Thai documentation
- `reports/en/`: English documentation

## Key Outputs

Data outputs:

- `data/prices_raw_v1.csv`
- `data/prices_features_v1.csv`
- `data/windows_v1.csv`
- `data/data_manifest_v1.csv`
- `data/window_manifest_v1.csv`

Evaluation outputs:

- `outputs/query_results_v1.csv`
- `outputs/method_summary_v1.csv`
- `outputs/window_length_summary_v1.csv`
- `outputs/representation_summary_v1.csv`
- `outputs/case_study_manifest_v1.csv`

## Main Result Pattern

The current run shows that both lower-bound methods preserve top-1 and top-k agreement with `full_dtw`. On average, `lb_keogh` prunes more candidates than `lb_kim`, but it has higher lower-bound runtime. `lb_kim` is looser but cheaper. The final interpretation should therefore compare pruning rate, runtime, bound tightness, and `efficiency_score` together. Adding Thai stocks improves dataset robustness and enables cross-market analysis without changing the main algorithms or schemas.
