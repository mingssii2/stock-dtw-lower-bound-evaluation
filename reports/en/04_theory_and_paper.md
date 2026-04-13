# Theory and Related Work

## Time-Series Similarity Search

Time-series similarity search retrieves series or subsequences whose shapes are closest to a query. In this project, the series are rolling windows of stock prices and daily returns. The task is not to predict the future; it is to compare historical patterns.

## Representation

`price_z` is the primary representation. It z-normalizes adjusted close prices within each window. This reduces the effect of different price levels across stocks and emphasizes the shape of price movement.

`ret_1d` is the secondary representation. It uses daily returns to represent day-to-day changes. This representation is usually noisier than `price_z`, which can make lower bounds less tight in some cases.

Adding Thai stocks does not change the representation theory. `price_z` is normalized per window and `ret_1d` is a return series, so both representations reduce the impact of different price levels and currencies across US/TH stocks.

## Rolling Windows

The time series are converted into rolling windows of length `20`, `40`, and `60`. Each window stores metadata such as ticker, date range, index range, and split role (`candidate` or `query`). Same-ticker windows are kept in the data output so that the evaluation stage can apply the trivial-match rule explicitly and reproducibly.

## Dynamic Time Warping

DTW measures distance between two series while allowing limited temporal warping. This makes it useful for shape matching when similar patterns occur slightly faster or slower. Its main drawback is computational cost.

In v1, `full_dtw` uses constrained DTW with Sakoe-Chiba radius `ceil(0.10 * window_length)`. This gives a clear warping definition and keeps LB_Keogh consistent with the same constraint.

## Lower Bounds

A lower bound is a distance estimate that is guaranteed to be no greater than the true DTW distance. If a candidate's lower bound is already worse than the current top-k threshold, the candidate can be pruned without computing full DTW.

`lb_kim` uses simple positional information such as endpoints. It is cheap but usually loose.

`lb_keogh` builds an envelope around the query using the warping radius and measures how far the candidate falls outside that envelope. It is often tighter than `lb_kim` but more expensive.

This project uses a two-way LB_Keogh cascade:

```text
max(LB_Keogh(candidate, query), LB_Keogh(query, candidate))
```

The reason is that LB_Keogh is directional. Using both directions makes the bound tighter while remaining a valid lower bound.

## Trivial-Match Rule

Similarity search on rolling windows must avoid trivial matches because nearby windows from the same ticker often overlap heavily. The rule is:

- Exclude exact self-matches.
- Exclude same-ticker windows whose overlap with the query is greater than 50% of the window length.
- Allow same-ticker windows that do not overlap or overlap within the threshold.

This rule belongs in the evaluation stage because it is a retrieval policy, not a data-cleaning rule.

## Metrics

`runtime_ms`: method runtime per query

`pruning_rate`: fraction of candidates removed before DTW

`top1_same_as_full_dtw`: whether the lower-bound method returns the same top-1 as the baseline

`topk_overlap_with_full_dtw`: top-k set overlap with the baseline

`lb_tightness_mean`: average lower-bound distance relative to true DTW distance

`efficiency_score`: the main originality metric:

```text
avg_pruning_rate / max(avg_lb_runtime_ms, 1e-12)
```

The `1e-12` safeguard prevents divide-by-zero if measured lower-bound runtime is zero due to timer resolution.

## Referenced Paper

Paper:

Yuqi Luo, Zhiyu Gong, Renqing He, Liming Yang, Xiaochun Yang, Haibin Yuan, and Xiaodong Liu. **An algorithm for improving lower bounds in dynamic time warping**. Expert Systems With Applications 279 (2025) 127405. DOI: `10.1016/j.eswa.2025.127405`

The main value of the paper is its framing of lower-bound research: a lower bound should be evaluated not only for correctness, but also for pruning power, tightness, and runtime overhead. A tighter lower bound is not automatically better if it is too expensive to compute.

Expanding the dataset to 20 US/Thai stocks is a dataset robustness improvement, not a new lower-bound method. It helps test the paper's framing under a more diverse dataset: pruning, tightness, and runtime overhead still need to be evaluated together.

## What This Project Uses From the Paper

- Lower bounds are used as pruning stages before DTW.
- Pruning rate and lower-bound tightness are central analysis dimensions.
- Runtime overhead of lower bounds is treated as part of the evaluation.
- Constrained DTW is kept consistent with the LB_Keogh envelope.
- LB_Keogh directionality motivates the two-way cascade used in the implementation.
- `LB_New` is tested as a separate extension to evaluate whether a tighter bound is worth the runtime overhead.
- Cascading + early abandoning on-the-fly is tested as a separate extension by using `LB_Kim` before `LB_Keogh` to reduce lower-bound screening runtime.

## What This Project Does Not Use

- It does not implement the PDTW plugin from the paper.
- It does not add `LB_New`, `LB_Petitjean`, or `LB_Webb` to the main v1 schema.
- It does not use the UCR classification benchmark.
- It does not run a large parameter search.
- It does not turn the project into forecasting or trading.

Note: after the locked v1 pipeline was completed, `LB_New` was added as an analysis-only extension under `outputs/extensions/`. It is still not treated as a main v1 lower-bound method because the locked scope remains `lb_kim` and `lb_keogh`.

A second useful extension is `LB_Keogh EA`, which applies the paper's early-abandoning insight while preserving exact top-k retrieval. The sample results suggest that it reduces runtime more effectively than `LB_New` and gives a clearer algorithmic optimization story.

## Why This Is Appropriate for the Final Project

The paper provides an algorithmic lens for explaining the value of lower bounds. This project applies that lens to stock windows with a reproducible data and evaluation pipeline. The contribution is not a new state-of-the-art lower bound; it is a clear experimental comparison with an originality component through `efficiency_score` and the analysis of pruning, tightness, runtime, and representation effects.
