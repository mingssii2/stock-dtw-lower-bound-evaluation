# Results Usage and Real-World Use Cases

This is the **final documentation** explaining how the results of this project translate into real-world value. It answers: what do the pruning rate, tightness, and runtime of the DTW lower bounds mean in practice?

---

## 1. What the Project Delivers

From an engineering perspective, this project ships:

1. A **DTW similarity-search engine** that is correctness-checked on the current main run (3,000/3,000 queries: top-1/top-k match `full_dtw`)
2. A **benchmark of 5 methods** on the same dataset: `full_dtw`, `lb_kim`, `lb_keogh`, `lb_new`, `lb_keogh_ea`
3. A **reproducible pipeline** (seed-locked, schema-locked) plus a zip package for the analysis team
4. A **decision rule** for which LB to use in which situation (see section 4)

> **Note**: runtime in ms depends on machine and run date, but **pruning rate** and **bound tightness** are deterministic — they do not change between runs on the same dataset.

---

## 2. What Each CSV Answers

| CSV | Answers | Example insight |
|---|---|---|
| `method_summary_v1.csv` | Which method is fast / prunes well per representation × length | `lb_keogh` prunes ~97% on price_z L60 |
| `query_results_v1.csv` | Per-query detail + distribution/outlier analysis | Can inspect all top-5 results per query |
| `runtime_tradeoff_summary_v1.csv` | Fastest overall by wall-clock runtime | Separates "prunes a lot" from "actually fast" |
| `query_runtime_winner_counts_v1.csv` | Which method wins how many of the 500 main-run queries in each group | Confirms averages are not dominated by outliers |
| `case_study_manifest_v1.csv` | Which queries to highlight in slides | Queries where lb_keogh prunes well and matches full_dtw |
| `extension_method_comparison_v1.csv` | Appendix: how much the paper extensions improve things | `lb_keogh_ea` ~4× faster than `lb_keogh` on price_z L40/L60 |
| `windows_v1.csv` | Enables plotting the actual series of a window | Use `series_json` to draw query vs candidate |

---

## 3. Quick Interpretation (cheat sheet)

```text
If the goal is "prune as much as possible" (minimize number of actual DTW calls)
  → use lb_keogh (or lb_new in the appendix)

If the goal is "fastest wall-clock runtime"
  → read runtime_tradeoff_summary_v1.csv
  → in the current run: lb_keogh wins on price_z L40/L60, full_dtw wins on ret_1d at all lengths

If the goal is "lowest per-query latency in a production-like setting"
  → consider lb_keogh_ea (extension), because it adds early abandoning
  → caveat: numba JIT warmup inflates the first call

If the data is returns (noisy)
  → every LB prunes less (lower pruning rate)
  → in many cases full_dtw is faster because LB overhead > benefit
```

---

## 4. Real-World Use Cases

### 4.1 Pattern discovery for a technical analyst

**Scenario**: An analyst notices an unusual 60-day pattern on AMZN and wants to know "where has this shape appeared before" across the 5-year history of 20 stocks.

**How**:
1. Pick a query window from `windows_v1.csv` (e.g. `AMZN_US_price_z_L60_01187_01246`)
2. Run the similarity search — `lb_keogh` prunes the 22,976 candidates down to ~452 (~2%)
3. DTW runs only on the survivors → top-5 most similar windows
4. Use `series_json` from `windows_v1.csv` to plot query vs top candidate

**Actual example from this project**: AMZN 60-day index 1187–1246 matches AMZN 60-day index 246–305 (DTW distance = 1.45). See [reports/th/06_actual_run_analysis.md](../th/06_actual_run_analysis.md) section 5.

**Benefit**: Finds self-similarity and cross-ticker analogs ~2× faster than full DTW on price_z L60.

### 4.2 Screening systems that issue tens of thousands of queries per day

**Scenario**: A stock-screening system receives "find windows similar to template A/B/C" queries at 10,000/day.

**Math**:
- `full_dtw`: 10,000 × ~68 ms ≈ 680 sec (~11 min)
- `lb_keogh`: 10,000 × ~33 ms ≈ 330 sec (~5.5 min)
- `lb_keogh_ea` (extension): ~7–8 ms on L60 → ~70–80 sec (~1 min)

**Benefit**: ~80–90% compute savings while retrieval remains exact vs `full_dtw`. At scale, the `lb_keogh_ea` extension (cascade + early abandoning) becomes more valuable than plain `lb_keogh`.

### 4.3 Research baseline for a paper or academic work

**Scenario**: A researcher wants to benchmark a new LB method against state-of-the-art.

**How**:
1. Drop the new algorithm into `evaluation_pipeline.py` (follow the `lb_kim_batch` pattern)
2. Run the pipeline — results appear in `query_results_v1.csv` and `method_summary_v1.csv` with the original schema intact
3. Compare pruning rate, tightness, runtime, efficiency_score against the 3 built-in baselines
4. Any bound violation is caught automatically by `max_bound_violation > 0`

**Benefit**: A reproducible benchmark on real market data (not just UCR archive) with built-in bound validation.

### 4.4 Teaching and coursework demonstrations

**Scenario**: An instructor wants to show "why lower bounds matter for DTW" with concrete evidence.

**How**:
- Use `reports/en/04_theory_and_paper.md` as theory backbone
- Use `reports/th/06_actual_run_analysis.md` as empirical evidence (Thai, has the AMZN case study)
- Pick 2–3 queries from `case_study_manifest_v1.csv` and plot:
  - what the LB curve looks like
  - what a pruned candidate looks like
  - what the true top-1 (that passed the LB) looks like

**Benefit**: Students see that a 97% pruning rate is not an abstract number — the top-1 result is still 100% correct.

### 4.5 Regime detection / historical-analog analysis

**Scenario**: A macro analyst wonders which historical regime the current period resembles.

**How**:
1. Set the most recent window (e.g., the last 60 days of an index) as the query
2. Run search against a corpus of indices or sector ETFs
3. Analyze top-5 matches — if most are from pre-crisis or recovery windows, the current regime resembles those
4. Use `ret_1d` if the focus is return structure, not price level

**Caveat**: In v1 the corpus is 20 individual stocks, not indices. Customize `config.yaml` for this use case.

---

## 5. Common Misuses to Avoid

1. **Don't use results as direct trading signals** — past similarity does not guarantee future behavior; top-1 is not a buy signal.
2. **Don't compare runtime in ms across machines** — use pruning rate and tightness for cross-project comparisons.
3. **Don't redefine `efficiency_score` to include full runtime** — it is `pruning_rate / lb_runtime_ms` only. For wall-clock speedup, read `runtime_tradeoff_summary`.
4. **Don't judge `lb_new` vs `lb_keogh` on a single runtime number** — tighter does not mean faster; also look at efficiency_score.
5. **Don't promote extensions (`lb_new`, `lb_keogh_ea`) to main results** — they live in `outputs/extensions/` and are appendix-only. They are not part of the locked v1 schema.

---

## 6. Checklist for the Analysis Team

1. ✅ Read `reports/en/00_analysis_start_here.md` first
2. ✅ Load `method_summary_v1.csv` for the main table
3. ✅ Load `runtime_tradeoff_summary_v1.csv` to separate "prunes well" from "actually fast"
4. ✅ Use `query_results_v1.csv` for boxplots / histograms of runtime and pruning
5. ✅ Join `query_results_v1.csv` with `windows_v1.csv` to plot case studies
6. ✅ Use `extension_method_comparison_v1.csv` only in the appendix
7. ✅ Cite pruning/tightness over absolute runtime; if runtime is cited, include hardware + run date

---

## 7. Extension Workflow (if the project is expanded)

- **Add more tickers**: edit `config.yaml`, add to `tickers`, rerun `data_pipeline.py` → `evaluation_pipeline.py`. All schemas remain unchanged.
- **Add a new representation**: add it to `config.yaml` (e.g., `log_ret`, `volatility`). Update `validate_data_outputs.py` with the new invariant checks.
- **Ensemble LBs**: run `lb_kim` cascade before `lb_keogh` with early abandoning — this is exactly the `lb_keogh_ea` pattern, use it as a reference.
- **Datasets beyond stocks**: the pipeline is not deeply coupled to yfinance. Any data source that produces the `prices_features_v1.csv` schema will plug in.
