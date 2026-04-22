# ภาพรวมโปรเจกต์

## ชื่อและเป้าหมาย

โปรเจกต์นี้มีชื่อว่า **Comparing the Effectiveness of Lower Bound Methods for Similarity Search in Stock Time Series** เป้าหมายคือเปรียบเทียบว่า lower bound methods ช่วยลดภาระการคำนวณ Dynamic Time Warping (DTW) ในงาน similarity search ของ stock time-series windows ได้มากแค่ไหน โดยยังรักษาผลการค้นหาให้ตรงกับ baseline `full_dtw`

งานนี้ไม่ใช่ระบบพยากรณ์ราคา ไม่ใช่ระบบ trading และไม่ใช้ deep learning จุดสำคัญคือการวัด trade-off ระหว่างความเร็ว การ prune candidate และความถูกต้องของผล nearest-neighbor retrieval

## คำถามวิจัยที่ต้องตอบ

1. lower bound methods (LB_Kim, LB_Keogh) ลดจำนวน DTW computations ได้มากแค่ไหน เมื่อรันบนข้อมูลจริงจากตลาดหุ้น
2. การ prune ด้วย LB ยังรักษา top-1 และ top-k agreement กับ full_dtw ได้จริงหรือไม่
3. วิธีใดคุ้มค่าที่สุดเมื่อดูทั้ง pruning power และ computation cost
4. ผลลัพธ์ขึ้นกับ representation (`price_z` vs `ret_1d`) และ window length (20/40/60) แค่ไหน
5. ถ้าขยาย dataset ครอบคลุมตลาด US + TH ผลเปลี่ยนหรือไม่
6. paper-inspired extensions (LB_New, LB_Keogh EA) ปรับปรุงได้จริงหรือไม่ คุ้มกับความซับซ้อนที่เพิ่มขึ้นหรือไม่

## แนวคิดทฤษฎีที่ใช้

- **Dynamic Time Warping (DTW)**: elastic distance ที่ยืดหด axis เวลาได้ เหมาะกับเปรียบเทียบ series ที่เริ่ม/จบไม่พร้อมกัน
- **Sakoe–Chiba band**: constrain warping path ให้เบี่ยง diagonal ไม่เกิน `w` จุด ลด complexity จาก O(n²) เหลือ O(nw) และยังช่วยให้ lower bounds ทำงานได้
- **LB_Kim (endpoints)**: ใช้ min/max ที่ปลาย series เป็น cheap bound — เร็วมากแต่ loose
- **LB_Keogh (envelope)**: สร้าง upper/lower envelope จาก query แล้ววัดระยะของ candidate ที่หลุด envelope — tight กว่า LB_Kim และ prune ได้เยอะกว่า
- **Two-way cascade**: เนื่องจาก LB_Keogh เป็น asymmetric จึงคำนวณทั้ง `LB(Q→C)` และ `LB(C→Q)` แล้ว max เพื่อ bound ที่ tight กว่า
- **Z-normalization**: แปลง series ให้มี mean=0 std=1 per window ก่อน DTW เพื่อเทียบ shape ล้วนๆ ไม่ให้ scale บังคับผล
- **Trivial-match filter**: ตัด self-match และ window จากหุ้นเดียวกันที่ overlap เกิน 50% เพื่อไม่ให้ match ที่ trivial ครอง top-k

## Scope ของ v1

- แหล่งข้อมูลเดียวคือ Yahoo Finance ผ่าน `yfinance`
- ticker universe ปัจจุบันมี 20 ตัว แบ่งเป็นหุ้น US 10 ตัวและหุ้นไทย 10 ตัว
- ใช้ daily data ด้วย `auto_adjust=False`
- ใช้ adjusted close เป็น `adj_close` (base series)
- representation หลักคือ `price_z` (z-normalized adjusted close per window)
- representation รองคือ `ret_1d` (log return 1 วัน, window ของ returns)
- window lengths คือ `20`, `40`, และ `60` วันทำการ
- baseline คือ `full_dtw` (constrained, Sakoe–Chiba radius = 10% ของ window length)
- lower bounds ที่ใช้คือ `lb_kim` และ `lb_keogh` (cascaded two-way)
- metric originality หลักคือ `efficiency_score = avg_pruning_rate / max(avg_lb_runtime_ms, 1e-12)`
- ขนาดทดลองของ main run ปัจจุบัน: 500 queries ต่อกลุ่ม × 6 กลุ่ม (representation × length) = 3,000 queries
- ขนาดทดลองของ appendix extensions: matched subset 50 queries ต่อกลุ่ม × 6 กลุ่ม = 300 queries
- paper-inspired extensions (analysis-only ไม่ปนกับ main v1): `lb_new` (row-minimum within band), `lb_keogh_ea` (LB_Kim cascade + LB_Keogh early abandoning)

## ข้อมูลที่ใช้จริง

ข้อมูลปัจจุบันเป็นข้อมูลหุ้นจริงจาก `yfinance` จำนวน 20 tickers แบ่งเป็น 2 markets:

US:

`AAPL`, `AMZN`, `GOOGL`, `JNJ`, `JPM`, `META`, `MSFT`, `NVDA`, `PG`, `XOM`

TH:

`PTT.BK`, `PTTEP.BK`, `AOT.BK`, `CPALL.BK`, `ADVANC.BK`, `KBANK.BK`, `BBL.BK`, `BDMS.BK`, `SCC.BK`, `DELTA.BK`

ช่วงวันที่ใน output ปัจจุบันคือ `2021-04-12` ถึง `2026-04-10` และมี raw price rows จำนวน `24,670` แถว หลังจากสร้าง features และ rolling windows แล้วได้ window rows จำนวน `143,280` แถว

## Workflow สรุป

1. **Data pipeline** (`src/data_pipeline.py`):
   - ดึงราคาจาก `yfinance` ต่อ ticker
   - clean: เช็ค missing/zero, เรียงวันที่, เพิ่ม `ret_1d` และ z-normalized per window
   - rolling windows: สร้างหน้าต่างทุก step = 1 วัน สำหรับ L = 20/40/60
   - เขียน manifest ทั้งระดับ ticker (`data_manifest_v1.csv`) และ window (`window_manifest_v1.csv`)

2. **Validation** (`src/validate_data_outputs.py`):
   - ตรวจ schema ตรงกับ template ใน `schemas/`
   - ตรวจ invariants เช่น z-score properties, date ordering, no duplicates

3. **Evaluation pipeline** (`src/evaluation_pipeline.py`):
   - ใน main run ปัจจุบัน ประเมิน query windows ที่มีอยู่ทั้งหมดต่อกลุ่ม (`500` ต่อกลุ่ม รวม `3,000` queries) เว้นแต่จะกำหนด CLI query limit เอง
   - สำหรับแต่ละ query: รัน `full_dtw` (baseline), `lb_kim` + DTW-on-residual, `lb_keogh_cascade` + DTW-on-residual
   - apply trivial-match filter
   - คำนวณ top-k results
   - วัด runtime, pruning rate, LB tightness, top-1/top-k agreement
   - สรุปเป็น `method_summary`, `window_length_summary`, `representation_summary`
   - เลือก case studies อัตโนมัติเขียนลง `case_study_manifest_v1.csv`

4. **Extensions** (analysis-only):
   - `src/lb_extension_experiment.py`: รัน `lb_new` บน appendix subset ที่เล็กกว่า
   - `src/lb_keogh_ea_experiment.py`: รัน `lb_keogh_ea` บน appendix subset ชุดเดียวกัน
   - `src/build_extension_comparison.py`: align main methods ให้ตรงกับ matched subset เดียวกันก่อน join เปรียบเทียบ
   - `src/runtime_tradeoff_analysis.py`: สร้าง `runtime_tradeoff_summary` และ `query_runtime_winner_counts`

5. **Packaging**: `src/package_analysis_outputs.py` zip ไฟล์ทุกอันสำหรับส่ง analysis team

## การตั้งค่า

`config.yaml` ล็อก parameters ทั้งหมด:
- `tickers` (US + TH)
- `start_date`, `end_date`
- `representations`, `window_lengths`
- `dtw_band_fraction = 0.1` (10% Sakoe–Chiba radius)
- `top_k = 5`
- main evaluation ใช้ query windows ที่มีอยู่ทั้งหมด ส่วน appendix extension scripts ตั้งค่า default เป็น matched subset 50 queries ต่อกลุ่มเพื่อควบคุมเวลาในการรัน

## โครงสร้างไฟล์หลัก

- `src/data_pipeline.py`: สร้าง data outputs จาก yfinance
- `src/validate_data_outputs.py`: ตรวจ schema และ invariant ของ data outputs
- `src/evaluation_pipeline.py`: รัน DTW baseline, lower-bound screening, metrics และ summaries
- `src/lb_extension_experiment.py`, `src/lb_keogh_ea_experiment.py`: extensions จาก paper
- `src/build_extension_comparison.py`: consolidate main + extension summaries
- `src/runtime_tradeoff_analysis.py`: runtime-focused analytics
- `src/package_analysis_outputs.py`: สร้าง zip ให้ analysis team
- `data/`: output จาก data pipeline
- `outputs/`: output จาก evaluation pipeline
- `outputs/extensions/`: output จาก paper extensions
- `outputs/analysis/`: runtime tradeoff outputs
- `reports/th/`, `reports/en/`: เอกสาร 2 ภาษา
- `schemas/`: template CSVs ที่ใช้ล็อก output schema

## Output สำคัญ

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

Analysis outputs:

- `outputs/analysis/runtime_tradeoff_summary_v1.csv`
- `outputs/analysis/query_runtime_winner_counts_v1.csv`

Extension outputs (appendix-only):

- `outputs/extensions/lb_new_query_results_v1.csv`
- `outputs/extensions/lb_new_summary_v1.csv`
- `outputs/extensions/lb_keogh_ea_query_results_v1.csv`
- `outputs/extensions/lb_keogh_ea_summary_v1.csv`
- `outputs/extensions/extension_method_comparison_v1.csv`

## สาระสำคัญของผลลัพธ์

ผลลัพธ์ main run ปัจจุบันชี้ว่า lower bounds ให้ผล retrieval ตรงกับ `full_dtw` ในระดับ top-1 และ top-k สำหรับ 3,000 main-evaluation queries (`avg_top1_agreement = 1.0`, `avg_topk_overlap = 1.0`) โดย `lb_keogh` prune candidate ได้สูงกว่า `lb_kim` โดยเฉลี่ย แต่มีต้นทุน lower-bound computation สูงกว่า ส่วน `lb_kim` มี bound หลวมกว่าแต่คำนวณเร็วกว่า ทำให้การแปลผลควรมองทั้ง pruning rate, runtime, bound tightness และ `efficiency_score` พร้อมกัน การเพิ่มหุ้นไทยทำให้ analysis สามารถพูดเรื่อง robustness ข้ามตลาดได้ โดยไม่เปลี่ยน algorithm หรือ schema หลัก

**ตัวเลข runtime จริง**: ดู `outputs/method_summary_v1.csv` ที่ regenerate ล่าสุด เพราะ runtime ขึ้นกับ hardware และวันที่รัน (ดู `reports/th/06_actual_run_analysis.md` สำหรับ snapshot ของ run เมื่อ 2026-04-18 พร้อมตัวอย่าง AMZN)

## ข้อจำกัดที่ควรรู้

- **ขนาด dataset**: 20 tickers × 5 ปี อาจเล็กเกินจะ extrapolate ไป portfolio ใหญ่
- **Yahoo Finance**: มี corporate action ที่ adjust ย้อนหลัง ดังนั้น full reproduction ต้องเก็บ snapshot ของ `prices_raw_v1.csv`
- **runtime dependency**: ตัวเลข ms ขึ้นกับเครื่อง, numba version, load จริงๆ ของเครื่อง การเทียบระหว่าง method ใน run เดียวกันมีความหมายมากกว่าตัวเลข absolute
- **Similarity ≠ predictive value**: การที่ window คล้ายกันในอดีต ไม่ได้แปลว่าอนาคตจะตาม ใช้เป็น pattern discovery เท่านั้น
- **ไม่มี transaction-cost หรือ liquidity modeling**: เพราะโปรเจกต์ไม่ได้เป็น trading system
