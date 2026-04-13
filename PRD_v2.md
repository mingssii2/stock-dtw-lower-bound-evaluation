# PRD_v2

## Project Title
Comparing the Effectiveness of Lower Bound Methods for Similarity Search in Stock Time Series

## Goal
Study how effective DTW lower bounds are for speeding up similarity search over stock time-series windows while keeping retrieval quality close to the full DTW baseline.

## Locked scope
- Task: similarity search, not forecasting or trading
- Baseline: full DTW
- Lower bounds: LB_Kim, LB_Keogh
- Primary representation: price_z
- Secondary representation: ret_1d
- Main originality: efficiency_score
- Optional extension: adaptive_selector

## Methodology note
For v1 evaluation, `full_dtw` is implemented as constrained DTW using a Sakoe-Chiba radius tied to the window length. `LB_Keogh` uses the same radius and is applied in a cascaded two-way form because LB_Keogh is not symmetric; this tightens pruning without adding a new lower-bound method.

## Data source
Yahoo Finance through yfinance.

## Trivial-match rule
Exclude exact self-match and same-ticker windows with overlap > 50% of window length.
