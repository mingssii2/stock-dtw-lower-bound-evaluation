# v2: Timing Methodology Fix — อะไรเปลี่ยนและทำไม

> รัน v2 นี้ใช้เมื่อ 2026-04-22 หลังพบ outlier ใน v1 (runtime ของ `lb_keogh_ea` ที่ w=20 พุ่ง 103 ms ผิดตรรกะ)

## สาเหตุของ outlier v1

1. Numba `@njit(cache=True)` ทำ on-disk AOT caching แต่การ **load cache** ครั้งแรกก็กิน overhead
2. CPU cache / TLB / Windows OS scheduler ไม่ได้ warm ในการรัน config แรก
3. Script เดิมวัด `runtime_ms` ด้วย `time.perf_counter()` **ครั้งเดียว** ต่อ query ไม่มี warm-up pass → config แรก (w=20) โดน overhead ไปเต็มๆ

## สิ่งที่เปลี่ยนใน v2

### 1. เพิ่ม `src/timing_utils.py`

- `warm_up_kernels(...)`: เรียก njit kernel ทุกตัวครั้งหนึ่งด้วย dummy array (ขนาด 4×window_length) ก่อน measurement ใดๆ — compile/cache load/CPU warm เกิดนอก timed path
- `time_median_ms(fn, repeats)`: รัน fn() N ครั้ง คืน median (ns-precision)
- Default `TIMING_REPEATS = 1` — เหตุผล: main evaluation ปัจจุบันมี 500 queries/config และ appendix subset มี 50 queries/config จึงมี distribution across queries มากพอให้ median/mean ดูดซับ noise ได้พอสมควร การเพิ่ม N ไม่เปลี่ยน summary อย่างมีนัยสำคัญ แต่เพิ่ม wall-clock หลายเท่า

### 2. Patch ทุก experiment script

- `evaluation_pipeline.py`: full_dtw/lb_kim/lb_keogh ทั้งหมดเรียก `time_median_ms` แทน `perf_counter()` แบบตรง; เพิ่ม `warm_up_kernels` ที่ต้น `run_pipeline`
- `lb_extension_experiment.py` (lb_new): เหมือนกัน
- `lb_keogh_ea_experiment.py`: เหมือนกัน

Schema CSV ไม่เปลี่ยน → downstream (`build_extension_comparison.py`, `build_word_report.py`) ใช้ได้ต่อ

### 3. เพิ่ม `src/build_enhanced_figures.py`

กราฟใหม่ที่แก้ประเด็นจาก anomaly doc:

| ไฟล์ | แก้อะไร |
|---|---|
| `fig_performance_grid_price_z.png` | 3×3 grid (metrics × window lengths) พร้อม **error bar (std ต่อ query)** + label "n/a" แทนแท่ง 0 สำหรับ `lb_keogh_ea.lb_runtime_ms` (EA ไม่มี LB pass แยก) |
| `fig_performance_grid_ret_1d.png` | เหมือนกัน สำหรับ ret_1d |
| `fig_speedup_vs_fulldtw.png` | Speedup ratio (full_dtw / method) — **machine-independent** เหมาะเทียบข้าม CPU |

## การตีความผลลัพธ์ v2

- Runtime absolute (ms) ยังคง **ใช้เทียบอันดับสัมพัทธ์** เท่านั้น รัน CPU ไม่ใช่ production benchmark
- Speedup ratio (`fig_speedup_vs_fulldtw.png`) เป็นตัวชี้วัดที่ portable ที่สุด
- Pruning rate / tightness เป็น algorithmic metric ไม่เปลี่ยนตามเครื่อง — ใช้ได้โดยตรง

## ไฟล์ที่ลงใน v2 zip

- CSV ทั้งหมดจาก re-run ใหม่ (`outputs/`, `outputs/extensions/`, `outputs/analysis/`)
- PNG ใน `reports/figures/` (ทั้งเดิมและใหม่)
- Doc: `reports/th/08_chart_anomaly_explanation.md`, `reports/th/09_v2_timing_methodology.md` (ไฟล์นี้)

## วิธีทำซ้ำ (reproducibility)

```bash
python src/evaluation_pipeline.py
python src/lb_extension_experiment.py
python src/lb_keogh_ea_experiment.py
python src/runtime_tradeoff_analysis.py
python src/build_extension_comparison.py
python src/build_enhanced_figures.py
python src/build_word_report.py
python src/package_analysis_outputs.py --output artifacts/analysis_package_v2.zip --include-extension-details --include-figures
```
