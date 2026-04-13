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
- case-study plot: query series เทียบกับ top candidate

## Interpretation Notes

- `top1_same_as_full_dtw = 1` หมายถึง lower-bound method คืน top-1 เดียวกับ baseline
- `topk_overlap_with_full_dtw = 1` หมายถึง top-k set ตรงกับ baseline ทั้งหมด
- `pruning_rate` สูงแปลว่าลด DTW computations ได้มาก
- `lb_tightness_mean` สูงแปลว่า lower bound ใกล้ DTW distance มากขึ้น
- `efficiency_score` สูงแปลว่า pruning ต่อ lower-bound runtime คุ้มกว่า
- ถ้า pruning สูงแต่ runtime ไม่ลด อาจแปลว่า lower-bound computation แพงเกินไปสำหรับ dataset ขนาดนี้

## ข้อควรระวัง

- อย่าสรุปว่า method เหมาะกับ trading เพราะโปรเจกต์นี้ไม่ได้ทดสอบผลตอบแทนหรือ risk
- อย่าเปรียบเทียบกับ forecasting models เพราะงานนี้เป็น similarity search
- อย่าแก้ output schema หลักเพื่อเพิ่ม diagnostic
- ถ้าทำ diagnostic เพิ่ม ให้เขียนไฟล์แยก เช่น `outputs/diagnostics/lb_keogh_one_way_vs_two_way_v1.csv`
