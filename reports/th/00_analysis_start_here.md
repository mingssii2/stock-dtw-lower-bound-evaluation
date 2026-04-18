# Analysis Start Here

เอกสารนี้เป็นไฟล์เดียวที่ฝั่ง analysis ควรอ่านก่อนเริ่มงาน

## ต้องได้รับอะไรบ้าง

ฝั่ง analysis ควรได้รับ 2 อย่าง:

1. GitHub repository นี้
2. ไฟล์ zip ชื่อ `analysis_package_v1.zip`

เหตุผล: CSV outputs เป็น generated artifacts และถูก ignore จาก Git ดังนั้นถ้าส่งแค่ GitHub repo จะได้โค้ดกับ docs แต่จะไม่ได้ไฟล์ผลลัพธ์จริง

## วิธีสร้าง zip สำหรับส่ง CSV

จากเครื่องที่มี outputs ปัจจุบัน ให้รัน:

```powershell
python src/package_analysis_outputs.py
```

ไฟล์ที่ได้:

```text
artifacts/analysis_package_v1.zip
```

ส่งไฟล์ zip นี้ให้ฝั่ง analysis พร้อมลิงก์ GitHub repo

ถ้าต้องการใส่ extension per-query detail ด้วย:

```powershell
python src/package_analysis_outputs.py --include-extension-details
```

โดยปกติไม่ต้องใส่ `data/prices_raw_v1.csv` เพราะ analysis ใช้ `prices_features_v1.csv`, `windows_v1.csv`, และ manifests ก็พอ

## เปิดไฟล์ไหนก่อน

เริ่มจากไฟล์เหล่านี้ใน zip:

1. `outputs/method_summary_v1.csv`
   - ตารางหลักของผล v1
   - ใช้ทำ summary table และกราฟ pruning/runtime/efficiency

2. `outputs/analysis/runtime_tradeoff_summary_v1.csv`
   - ใช้ตอบว่า method ไหนเร็วที่สุดจริงตาม wall-clock runtime
   - ช่วยแยกประเด็น pruning rate ออกจาก fastest overall

3. `outputs/analysis/query_runtime_winner_counts_v1.csv`
   - ใช้นับว่า method ไหนชนะ runtime ระดับ query บ่อยที่สุด

4. `data/data_manifest_v1.csv`
   - ใช้ยืนยันว่า dataset มีหุ้น US/TH ครบ 20 ตัว

5. `data/windows_v1.csv`
   - ใช้ plot case study จาก `series_json`
   - ใช้ join metadata เช่น ticker, market, representation, window length

## ผลหลักที่ควรเล่า

- `lb_keogh` prune และ tight กว่า `lb_kim`
- lower-bound methods ยัง match top-1/top-k กับ `full_dtw`
- `price_z` เหมาะกับ lower-bound pruning มากกว่า `ret_1d`
- `lb_keogh` เป็น fastest overall ใน `price_z` window length 40 และ 60
- `ret_1d` ยังมักเป็นกรณีที่ `full_dtw` เร็วกว่า เพราะ lower-bound overhead สูงกว่า benefit
- `efficiency_score` ไม่ใช่ total runtime speedup แต่เป็น pruning ต่อ lower-bound runtime

## ไฟล์ extension ใช้ยังไง

ไฟล์ใน `outputs/extensions/` ใช้เป็น appendix เท่านั้น:

- `LB_New`: ใช้เล่าว่า bound ที่ tight ขึ้นอาจ prune ดีขึ้นเล็กน้อย แต่มี overhead เพิ่ม
- `LB_Keogh EA`: ใช้เล่าว่า early abandoning/cascading ช่วย runtime ได้มากโดยยังรักษา exact top-k

อย่านำ extension outputs ไปปนกับ main v1 results เว้นแต่เขียนชัดว่าเป็น experiment เสริม

## ถ้าต้องการอ่าน docs เพิ่ม

อ่านเพิ่มตามงานที่ทำ:

- ภาพรวมโปรเจกต์: `reports/th/01_project_overview.md`
- Pipeline ทั้งหมด: `reports/th/02_project_pipeline.md`
- คู่มือ analysis แบบละเอียด: `reports/th/03_analysis_guide.md`
- ทฤษฎีและ paper: `reports/th/04_theory_and_paper.md`
- สรุปผลรันจริงพร้อมตัวอย่างเชิงปฏิบัติ: `reports/th/06_actual_run_analysis.md`
- การใช้งานผลลัพธ์และ real-world use cases: `reports/th/07_results_usage_and_use_cases.md`

แต่สำหรับเริ่ม analysis ให้ใช้ไฟล์นี้พอ
