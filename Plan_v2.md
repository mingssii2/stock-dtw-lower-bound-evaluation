# Plan_v2

## Data Pipeline

- ดาวน์โหลด stock data จาก yfinance
- สร้าง raw, feature, และ rolling-window tables
- เขียน data manifests
- ตรวจ schema ให้ตรงกับ template CSV files

## Evaluation Pipeline

- รัน constrained `full_dtw` baseline
- ใช้ `lb_kim` และ cascaded two-way `lb_keogh` สำหรับ lower-bound screening
- ใช้ retrieval-time trivial-match filtering
- สร้าง query-level outputs และ summary-level outputs
- คำนวณ `efficiency_score`

## Report And Presentation

- อ่าน summary outputs และ case-study manifest
- สร้าง figures, tables, results discussion, limitations, และ slides
- อธิบายว่า lower bounds ช่วยหรือไม่ โดยพิจารณา pruning, runtime, tightness, top-K agreement, และ efficiency score
