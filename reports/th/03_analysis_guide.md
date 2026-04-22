# Analysis Guide

เอกสารนี้อธิบายว่า analysis stage จะได้รับ input อะไร และควรนำไปใช้ตอบคำถามวิจัยอย่างไร

## คำถามหลักที่ต้องตอบ

1. `lb_kim` และ `lb_keogh` ลดจำนวน DTW computations ได้มากแค่ไหน
2. lower bounds ยังให้ nearest-neighbor results ตรงกับ `full_dtw` หรือไม่
3. วิธีใดคุ้มค่ากว่าเมื่อรวมทั้ง pruning และ lower-bound runtime
4. ผลลัพธ์เปลี่ยนตาม representation (`price_z`, `ret_1d`) และ window length (`20`, `40`, `60`) อย่างไร
5. ผลลัพธ์ยังสอดคล้องกันไหมเมื่อ dataset ครอบคลุมทั้งหุ้น US และหุ้นไทย
6. case studies ใดใช้เล่าให้เห็นพฤติกรรมของ method ได้ชัดเจนที่สุด

## Input สำหรับ analysis

### `outputs/method_summary_v1.csv`

ใช้เป็นตารางหลักของผลการทดลอง มีค่าเฉลี่ยแยกตาม method, representation และ window length

คอลัมน์สำคัญ:

- `method`
- `representation`
- `window_length`
- `n_queries`
- `avg_runtime_ms`
- `avg_pruning_rate`
- `avg_top1_agreement`
- `avg_topk_overlap`
- `avg_lb_tightness`
- `efficiency_score`

การใช้:

- ทำตารางสรุป final report
- เปรียบเทียบ `lb_kim` vs `lb_keogh`
- วิเคราะห์ว่า method ใด prune มากกว่าและคุ้มค่ากว่า
- ใช้เป็นผลหลักของ 20-stock experiment

### `outputs/query_results_v1.csv`

เป็นผลระดับ query ใช้สำหรับตรวจรายละเอียดและทำกราฟ distribution

คอลัมน์สำคัญ:

- `query_window_id`
- `method`
- `runtime_ms`
- `n_candidates_total`
- `n_candidates_pruned`
- `n_candidates_evaluated`
- `pruning_rate`
- `top1_same_as_full_dtw`
- `topk_overlap_with_full_dtw`
- `lb_runtime_ms`
- `dtw_runtime_after_pruning_ms`
- `lb_tightness_mean`

การใช้:

- ทำ boxplot หรือ histogram ของ runtime/pruning
- ตรวจ outlier queries
- verify ว่า lower-bound methods ยัง match `full_dtw`
- สร้าง diagnostic เพิ่ม เช่น one-way vs two-way LB_Keogh

### `outputs/analysis/runtime_tradeoff_summary_v1.csv`

เป็นตาราง analysis-only ที่สร้างจาก `query_results_v1.csv` เพื่อดูว่า method ใดเร็วที่สุดจริงตาม wall-clock runtime ไม่ใช่ดูแค่ pruning rate

คอลัมน์สำคัญ:

- `fastest_method_by_mean`
- `fastest_method_by_median`
- `best_lower_bound_method_by_mean`
- `best_lower_bound_pruning_rate`
- `speedup_fastest_mean_vs_full_dtw`
- `speedup_best_lb_mean_vs_full_dtw`
- `runtime_interpretation`

การใช้:

- ตอบคำถามว่า fastest overall method คืออะไรในแต่ละ representation/window length
- แยกข้อสรุป "prune ได้เยอะ" ออกจาก "เร็วที่สุดจริง"
- อธิบายกรณีที่ lower bound prune ได้มากแต่ runtime ยังไม่ชนะ `full_dtw`
- ใช้ `median` คู่กับ `mean` เพื่อดูความไวต่อ cold-start/outlier runtime

### `outputs/analysis/query_runtime_winner_counts_v1.csv`

เป็นตาราง analysis-only ที่นับระดับ query ว่า method ใด runtime ต่ำที่สุดบ่อยแค่ไหน

คอลัมน์สำคัญ:

- `method`
- `n_queries`
- `n_query_wins`
- `win_rate`
- `median_winning_margin_ms`

การใช้:

- ทำกราฟ stacked/grouped bar ว่าแต่ละ method ชนะกี่ query
- ตรวจว่า average runtime ถูกครอบงำโดย outlier หรือไม่
- ใช้ประกอบข้อสรุป fastest method overall ให้ละเอียดขึ้น

### `outputs/window_length_summary_v1.csv`

ใช้ดูผลตาม window length

การใช้:

- เปรียบเทียบว่า window ยาวขึ้นทำให้ runtime และ pruning เปลี่ยนอย่างไร
- วิเคราะห์ว่า bound tightness ดีขึ้นหรือแย่ลงเมื่อ length เปลี่ยน

### `outputs/representation_summary_v1.csv`

ใช้ดูผลตาม representation

การใช้:

- เปรียบเทียบ `price_z` กับ `ret_1d`
- อธิบายว่ารูปร่างราคาแบบ z-normalized และ return series ส่งผลต่อ lower-bound behavior ต่างกันอย่างไร

### `outputs/case_study_manifest_v1.csv`

ใช้เลือกตัวอย่างสำหรับเล่าใน report/slides

การใช้:

- เลือก query ที่ lower bound ทำงานดีและยัง match top-1 กับ `full_dtw`
- ใช้ร่วมกับ `data/windows_v1.csv` เพื่อ plot query/candidate windows

### `data/data_manifest_v1.csv`

ใช้ตรวจ dataset coverage ราย ticker และราย market

คอลัมน์สำคัญ:

- `ticker`
- `market`
- `min_date`
- `max_date`
- `n_rows_raw`
- `n_rows_valid`
- `status`

การใช้:

- ยืนยันว่าหุ้นทั้ง 20 ตัวผ่าน `status = ok`
- เปรียบเทียบจำนวน trading days ระหว่าง US และ TH
- อธิบายว่าความต่างของ market calendar ถูกจัดการตั้งแต่ data cleaning แล้ว

### `data/windows_v1.csv`

ใช้เมื่อ analysis ต้องการ plot series หรือดึง metadata ของ windows

คอลัมน์สำคัญ:

- `window_id`
- `ticker`
- `market`
- `representation`
- `window_length`
- `split_role`
- `start_date`
- `end_date`
- `start_idx`
- `end_idx`
- `series_json`

การใช้:

- plot query window
- plot retrieved candidate window
- ตรวจ overlap และ ticker metadata
- map query/candidate windows เป็น market group เช่น US หรือ TH

## Market Coverage Analysis

dataset ปัจจุบันมีหุ้น US 10 ตัวและหุ้นไทย 10 ตัว analysis สามารถเพิ่มมุม robustness ได้โดย join `query_results_v1.csv` กับ `data/windows_v1.csv` ผ่าน `query_window_id = window_id` แล้วใช้ `market` ของ query เพื่อดูว่า metric เปลี่ยนตาม market หรือไม่

คำถามที่ควรตอบ:

- query จากหุ้น US และหุ้นไทยมี pruning rate ต่างกันไหม
- `price_z` ทำงานสม่ำเสมอข้าม market กว่า `ret_1d` หรือไม่
- lower-bound runtime เพิ่มขึ้นอย่างไรเมื่อ candidate pool ใหญ่ขึ้นเป็น 20 stocks
- case study ที่มาจากหุ้นไทยให้ pattern ที่ต่างจากหุ้น US หรือไม่

## Figures ที่ควรมี

- bar chart: average pruning rate by method
- bar chart: efficiency score by method
- line/bar chart: runtime by window length
- grouped chart: `price_z` vs `ret_1d`
- grouped chart: US vs TH query market
- scatter plot: bound tightness vs pruning rate
- grouped bar chart: fastest method by wall-clock runtime
- stacked/grouped bar chart: query-level runtime winner counts
- case-study plot: query series เทียบกับ top candidate

## Interpretation Notes

- `top1_same_as_full_dtw = 1` หมายถึง lower-bound method คืน top-1 เดียวกับ baseline
- `topk_overlap_with_full_dtw = 1` หมายถึง top-k set ตรงกับ baseline ทั้งหมด
- `pruning_rate` สูงแปลว่าลด DTW computations ได้มาก
- `lb_tightness_mean` สูงแปลว่า lower bound ใกล้ DTW distance มากขึ้น
- `efficiency_score` สูงแปลว่า pruning ต่อ lower-bound runtime คุ้มกว่า
- ถ้า pruning สูงแต่ runtime ไม่ลด อาจแปลว่า lower-bound computation แพงเกินไปสำหรับ dataset ขนาดนี้
- `speedup_fastest_mean_vs_full_dtw > 1` แปลว่า method ที่เร็วที่สุดเร็วกว่า baseline โดยเฉลี่ย
- `speedup_best_lb_mean_vs_full_dtw < 1` แปลว่า lower bound ที่เร็วที่สุดยังช้ากว่า `full_dtw` แม้จะ prune ได้
- `fastest_method_by_mean` และ `fastest_method_by_median` ต่างกันได้เมื่อมี cold-start หรือ outlier runtime

## ข้อควรระวัง

- อย่าสรุปว่า method เหมาะกับ trading เพราะโปรเจกต์นี้ไม่ได้ทดสอบผลตอบแทนหรือ risk
- อย่าเปรียบเทียบกับ forecasting models เพราะงานนี้เป็น similarity search
- อย่าแก้ output schema หลักเพื่อเพิ่ม diagnostic
- ถ้าทำ diagnostic เพิ่ม ให้เขียนไฟล์แยก เช่น `outputs/diagnostics/lb_keogh_one_way_vs_two_way_v1.csv`

## Experimental Extension: LB_New

มีผลทดลองเสริมจาก `src/lb_extension_experiment.py` ที่เขียน output ไปที่:

- `outputs/extensions/lb_new_query_results_v1.csv`
- `outputs/extensions/lb_new_summary_v1.csv`

ตารางเปรียบเทียบแบบ consolidated สร้างด้วย `src/build_extension_comparison.py` ที่เขียน:

- `outputs/extensions/extension_method_comparison_v1.csv`

ใช้ไฟล์นี้เพื่อตอบคำถามเสริมว่า lower bound ที่ tight กว่า `lb_keogh` เล็กน้อยคุ้มกับ runtime overhead หรือไม่ ผล matched appendix subset (`50` queries/group) ชี้ว่า `lb_new` ให้ pruning เฉลี่ยสูงกว่า `lb_keogh` เล็กน้อยบน query ชุดเดียวกัน แต่ใช้ lower-bound runtime มากกว่า จึงเหมาะเป็น appendix เพื่อสนับสนุนข้อสรุปจาก paper ว่า tightness/pruning ต้องดูคู่กับ runtime ไม่ใช่ดูตัวใดตัวหนึ่ง

## Experimental Extension: LB_Keogh Early Abandoning

มีผลทดลองเสริมจาก `src/lb_keogh_ea_experiment.py` ที่เขียน output ไปที่:

- `outputs/extensions/lb_keogh_ea_query_results_v1.csv`
- `outputs/extensions/lb_keogh_ea_summary_v1.csv`

extension นี้ใช้แนวคิดจาก paper เรื่อง cascading lower bounds และ early abandoning on-the-fly โดยใช้ `LB_Kim` เป็น cheap cascade เพื่อเรียง/prune candidate ก่อน แล้วคำนวณ `LB_Keogh` แบบหยุดกลางคันเมื่อ partial lower-bound distance เกิน top-k cutoff ปัจจุบัน การ prune ยังอิง lower bound ที่ถูกต้อง จึงควรให้ top-k ตรงกับ `full_dtw`

ผล matched appendix subset (`50` queries/group) ชี้ว่า `lb_keogh_ea` เหมาะกับ analysis มากกว่า `lb_new`: top-k agreement ยังเป็น `1.0`, pruning ใกล้กับ `lb_keogh` และบน `price_z` window ยาว (L40/L60) runtime เฉลี่ยลดจากประมาณ `62 ms` และ `51 ms` ของ `lb_keogh` เหลือประมาณ `7 ms` และ `12 ms` ตามลำดับ ขณะเดียวกัน `avg_lb_runtime_ms` ของ `lb_keogh_ea` ควรตีความเป็น `n/a` เพราะไม่มี lower-bound pre-filter phase แยกออกจาก search loop จึงเป็น evidence ที่ดีว่าการ optimize วิธีใช้ lower bound อาจคุ้มกว่าการเพิ่ม lower bound ที่ tight แต่แพงกว่า
