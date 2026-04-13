# ภาพรวมโปรเจกต์

## ชื่อและเป้าหมาย

โปรเจกต์นี้มีชื่อว่า **Comparing the Effectiveness of Lower Bound Methods for Similarity Search in Stock Time Series** เป้าหมายคือเปรียบเทียบว่า lower bound methods ช่วยลดภาระการคำนวณ Dynamic Time Warping (DTW) ในงาน similarity search ของ stock time-series windows ได้มากแค่ไหน โดยยังรักษาผลการค้นหาให้ตรงกับ baseline `full_dtw`

งานนี้ไม่ใช่ระบบพยากรณ์ราคา ไม่ใช่ระบบ trading และไม่ใช้ deep learning จุดสำคัญคือการวัด trade-off ระหว่างความเร็ว การ prune candidate และความถูกต้องของผล nearest-neighbor retrieval

## Scope ของ v1

- แหล่งข้อมูลเดียวคือ Yahoo Finance ผ่าน `yfinance`
- ticker universe ปัจจุบันมี 20 ตัว แบ่งเป็นหุ้น US 10 ตัวและหุ้นไทย 10 ตัว
- ใช้ daily data ด้วย `auto_adjust=False`
- ใช้ adjusted close เป็น `adj_close`
- representation หลักคือ `price_z`
- representation รองคือ `ret_1d`
- window lengths คือ `20`, `40`, และ `60`
- baseline คือ `full_dtw`
- lower bounds ที่ใช้คือ `lb_kim` และ `lb_keogh`
- metric originality หลักคือ `efficiency_score`

## ข้อมูลที่ใช้จริง

ข้อมูลปัจจุบันเป็นข้อมูลหุ้นจริงจาก `yfinance` จำนวน 20 tickers แบ่งเป็น 2 markets:

US:

`AAPL`, `AMZN`, `GOOGL`, `JNJ`, `JPM`, `META`, `MSFT`, `NVDA`, `PG`, `XOM`

TH:

`PTT.BK`, `PTTEP.BK`, `AOT.BK`, `CPALL.BK`, `ADVANC.BK`, `KBANK.BK`, `BBL.BK`, `BDMS.BK`, `SCC.BK`, `DELTA.BK`

ช่วงวันที่ใน output ปัจจุบันคือ `2021-04-12` ถึง `2026-04-10` และมี raw price rows จำนวน `24,670` แถว หลังจากสร้าง features และ rolling windows แล้วได้ window rows จำนวน `143,280` แถว

## โครงสร้างไฟล์หลัก

- `src/data_pipeline.py`: สร้าง data outputs จาก yfinance
- `src/validate_data_outputs.py`: ตรวจ schema และ invariant ของ data outputs
- `src/evaluation_pipeline.py`: รัน DTW baseline, lower-bound screening, metrics และ summaries
- `data/`: output จาก data pipeline
- `outputs/`: output จาก evaluation pipeline
- `reports/th/`: เอกสารภาษาไทย
- `reports/en/`: เอกสารภาษาอังกฤษ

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

## สาระสำคัญของผลลัพธ์

ผลลัพธ์ปัจจุบันชี้ว่า lower bounds ให้ผล retrieval ตรงกับ `full_dtw` ในระดับ top-1 และ top-k สำหรับการทดลองที่รันแล้ว โดย `lb_keogh` prune candidate ได้สูงกว่า `lb_kim` โดยเฉลี่ย แต่มีต้นทุน lower-bound computation สูงกว่า ส่วน `lb_kim` มี bound หลวมกว่าแต่คำนวณเร็วกว่า ทำให้การแปลผลควรมองทั้ง pruning rate, runtime, bound tightness และ `efficiency_score` พร้อมกัน การเพิ่มหุ้นไทยทำให้ analysis สามารถพูดเรื่อง robustness ข้ามตลาดได้ โดยไม่เปลี่ยน algorithm หรือ schema หลัก
