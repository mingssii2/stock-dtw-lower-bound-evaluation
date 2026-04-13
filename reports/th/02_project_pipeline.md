# Pipeline ทั้งโปรเจกต์

เอกสารนี้อธิบาย pipeline แบบ end-to-end โดยแบ่งเป็น 3 ส่วน: data preprocessing, algorithm + evaluation, และ analysis

## 1. Data Preprocessing

Script หลัก:

```powershell
python src/data_pipeline.py
```

หน้าที่:

- ดาวน์โหลด daily stock data จาก `yfinance`
- ใช้ `auto_adjust=False`
- เก็บ `adj_close` จาก adjusted close
- อ่าน ticker universe จาก `config.yaml` พร้อม market/currency ต่อ ticker
- รองรับ dataset ผสม US/TH โดยไม่เปลี่ยน CSV schema
- clean และ validate required columns
- สร้าง feature `ret_1d`
- สร้าง rolling windows สำหรับ `price_z` และ `ret_1d`
- z-normalize `price_z` ต่อ window
- แยก window เป็น `candidate` และ `query`
- เขียน manifest เพื่อบอก coverage และจำนวน rows

Input:

- `config.yaml`
- `schemas/prices_raw_template.csv`
- `schemas/prices_features_template.csv`
- `schemas/windows_template.csv`
- `schemas/data_manifest_template.csv`
- `schemas/window_manifest_template.csv`
- Yahoo Finance data ผ่าน `yfinance`
- ticker universe 20 ตัวใน `config.yaml`

Output:

- `data/prices_raw_v1.csv`
- `data/prices_features_v1.csv`
- `data/windows_v1.csv`
- `data/data_manifest_v1.csv`
- `data/window_manifest_v1.csv`

Validation:

- fail ถ้า required columns หาย
- fail ถ้า output schema ไม่ตรง template
- fail ถ้า window length ไม่ถูกต้อง
- fail ถ้า `series_json` ไม่สามารถ parse เป็น numeric array ตามความยาวที่กำหนด
- drop แถว raw ที่ OHLCV/`adj_close` ไม่ครบ เพื่อกัน calendar mismatch จากการดาวน์โหลดหุ้นหลายตลาดพร้อมกัน
- fail ถ้า ticker ใดใน manifest ไม่ได้ status `ok`

## 2. Algorithm + Evaluation

Script หลัก:

```powershell
python src/evaluation_pipeline.py
```

หน้าที่:

- โหลด `data/windows_v1.csv`
- validate schema กับ template
- แยก windows ตาม `(representation, window_length)`
- ใช้ query windows ค้นหา candidate windows
- candidate pool เป็น global pool ภายใน representation/window length เดียวกัน จึงค้นหาได้ทั้งข้ามหุ้นและข้ามตลาด
- ใช้ trivial-match filtering ตอน retrieval
- รัน `full_dtw`, `lb_kim`, และ `lb_keogh`
- คำนวณ query-level metrics
- aggregate เป็น summary tables
- เลือก case-study queries

Input:

- `data/windows_v1.csv`
- `schemas/query_results_template.csv`
- `schemas/method_summary_template.csv`
- `schemas/window_length_summary_template.csv`
- `schemas/representation_summary_template.csv`
- `schemas/case_study_manifest_template.csv`
- `config.yaml`

Output:

- `outputs/query_results_v1.csv`
- `outputs/method_summary_v1.csv`
- `outputs/window_length_summary_v1.csv`
- `outputs/representation_summary_v1.csv`
- `outputs/case_study_manifest_v1.csv`

Current output scale:

- `data/prices_raw_v1.csv`: `24,670` rows
- `data/windows_v1.csv`: `143,280` rows
- `outputs/query_results_v1.csv`: `9,000` rows

Retrieval rule:

- exclude exact self-match
- exclude same-ticker windows ที่ overlap กับ query มากกว่า `0.50 * window_length`
- allow same-ticker windows ที่ไม่ overlap หรือ overlap ไม่เกิน threshold

Distance methods:

- `full_dtw`: constrained DTW ด้วย Sakoe-Chiba radius `ceil(0.10 * window_length)`
- `lb_kim`: endpoint lower bound แล้วค่อยคำนวณ DTW เฉพาะ candidate ที่ยังมีโอกาสติด top-k
- `lb_keogh`: two-way LB_Keogh cascade โดยใช้ `max(LB_Keogh(candidate, query), LB_Keogh(query, candidate))`

Metrics หลัก:

- `runtime_ms`
- `pruning_rate`
- `top1_same_as_full_dtw`
- `topk_overlap_with_full_dtw`
- `lb_tightness_mean`
- `efficiency_score`

## 3. Analysis

Analysis ไม่ควรเปลี่ยน schema หลัก และไม่ควร rerun data ingestion ถ้าไม่จำเป็น

Script เสริมสำหรับ runtime tradeoff:

```powershell
python src/runtime_tradeoff_analysis.py
```

Input หลัก:

- `outputs/method_summary_v1.csv`
- `outputs/window_length_summary_v1.csv`
- `outputs/representation_summary_v1.csv`
- `outputs/query_results_v1.csv`
- `outputs/case_study_manifest_v1.csv`
- `outputs/analysis/runtime_tradeoff_summary_v1.csv`
- `outputs/analysis/query_runtime_winner_counts_v1.csv`

Output ที่คาดหวัง:

- ตารางสรุปสำหรับ report/slides
- กราฟเปรียบเทียบ runtime, pruning rate, efficiency score, และ lower-bound tightness
- ตาราง fastest overall method และ query-level runtime winner
- case-study narratives ที่อธิบาย query ตัวอย่าง
- ข้อสรุปว่า lower bound ใดเหมาะกับ representation/window length แบบใด
- market coverage discussion เช่น US vs TH โดยใช้ `market` column จาก data/windows

Runtime tradeoff analysis:

- `runtime_tradeoff_summary_v1.csv` ใช้ตอบว่า method ใดเร็วที่สุดจริงตาม wall-clock runtime ในแต่ละ representation/window length
- `query_runtime_winner_counts_v1.csv` ใช้นับว่าแต่ละ method ชนะ runtime ระดับ query บ่อยแค่ไหน
- speedup ที่มากกว่า `1.0` แปลว่าเร็วกกว่า `full_dtw`; ถ้าน้อยกว่า `1.0` แปลว่าช้ากว่า baseline
- metric นี้เป็น analysis-only เพื่อแยกประเด็น "prune ได้มาก" ออกจาก "เร็วที่สุดจริง"

Analysis-only diagnostic ที่เพิ่มได้โดยไม่เปลี่ยน main schema:

- one-way vs two-way LB_Keogh diagnostic
- ตรวจว่า two-way cascade เพิ่ม tightness/pruning เท่าไรเมื่อเทียบกับ one-way
- เก็บผลในไฟล์ diagnostic แยก ไม่ปนกับ output schema หลัก

Experimental lower-bound extension:

```powershell
python src/lb_extension_experiment.py
python src/lb_keogh_ea_experiment.py
```

extensions เหล่านี้ประเมินแนวคิดจาก paper แบบ analysis-only และเขียนผลไปที่:

- `outputs/extensions/lb_new_query_results_v1.csv`
- `outputs/extensions/lb_new_summary_v1.csv`
- `outputs/extensions/lb_keogh_ea_query_results_v1.csv`
- `outputs/extensions/lb_keogh_ea_summary_v1.csv`

ผลนี้ไม่ใช่ output schema หลักของ v1 และไม่ควรนำไปปนกับ `method_summary_v1.csv` เว้นแต่จะอธิบายชัดว่าเป็น appendix/extension experiment

## คำสั่งตรวจความพร้อม

```powershell
python -m py_compile src/data_pipeline.py src/evaluation_pipeline.py src/validate_data_outputs.py src/runtime_tradeoff_analysis.py
python src/validate_data_outputs.py
python src/evaluation_pipeline.py --query-limit-per-group 2 --output-dir outputs_smoke
python src/evaluation_pipeline.py
python src/runtime_tradeoff_analysis.py
```
