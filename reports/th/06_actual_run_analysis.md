# สรุปผลการวิเคราะห์จริง (Actual Run)

ไฟล์นี้สรุปผลที่ได้จากการรันโค้ดจริงทุกขั้นตอน พร้อมตัวอย่างเชิงปฏิบัติเพื่อให้เข้าใจง่าย เหมาะกับการใช้ประกอบการนำเสนอและรายงาน

> **หมายเหตุเรื่องตัวเลข runtime**: ค่า `avg runtime (ms)` ในตารางนี้ขึ้นกับเครื่องและวันที่รัน (ค่าที่แสดงมาจากการรันเมื่อ **2026-04-18** บน Windows 11 / Python ปกติ ไม่ใช่ server เฉพาะ) ค่า runtime ที่แท้จริงของแต่ละการรันให้ดูจาก `outputs/method_summary_v1.csv` ที่ regenerate ล่าสุด ส่วนค่า **pruning rate**, **lb tightness**, **top-1/top-k agreement** เป็น deterministic — เหมือนกันทุกรันถ้า dataset เดียวกัน ยกเว้นกรณีที่ yfinance ปรับข้อมูลย้อนหลัง

---

## 1. บริบทโดยย่อ

- **โจทย์**: Similarity search บน time series ของราคาหุ้น โดยเปรียบเทียบว่า lower bound (LB) ของ DTW ช่วยลดเวลา DTW ได้จริงโดยที่ผลลัพธ์ top-k ยังเท่าเดิมหรือไม่
- **ข้อมูล**: ราคาหุ้นรายวัน 5 ปี จาก Yahoo Finance, 20 ตัว (US 10 + TH 10) ผ่าน `yfinance`
- **การแทนข้อมูล (representation)**:
  - `price_z` — ราคาที่ z-normalize ต่อ window
  - `ret_1d` — ผลตอบแทนรายวัน
- **ความยาว window**: 20, 40, 60 วัน
- **วิธีหลัก**: `full_dtw` (constrained DTW, Sakoe–Chiba radius = 10% ของ window length), `lb_kim` (endpoints), `lb_keogh` (cascaded two-way)
- **ส่วนต่อขยายจากเปเปอร์**: `lb_new` และ `lb_keogh_ea` (early abandoning)
- **ขนาดทดลอง**: ทั้งหมด 50 query × 6 กลุ่ม (representation × length) = 300 query
- **trivial-match filter**: ตัด self-match และ window ของหุ้นเดียวกันที่ overlap เกิน 50%

---

## 2. ตารางผลเฉลี่ย (จาก `outputs/method_summary_v1.csv`)

| representation | length | method | avg runtime (ms) | pruning rate | LB tightness | top-1 ตรง full_dtw |
|---|---|---|---:|---:|---:|---:|
| price_z | 20 | full_dtw | 27.16 | 0.00 | – | 1.00 |
| price_z | 20 | lb_kim | 61.44 | 0.76 | 0.47 | 1.00 |
| price_z | 20 | lb_keogh | **26.92** | 0.95 | 0.76 | 1.00 |
| price_z | 40 | full_dtw | 31.28 | 0.00 | – | 1.00 |
| price_z | 40 | lb_kim | 64.01 | 0.69 | 0.37 | 1.00 |
| price_z | 40 | lb_keogh | **23.53** | 0.97 | 0.75 | 1.00 |
| price_z | 60 | full_dtw | 68.66 | 0.00 | – | 1.00 |
| price_z | 60 | lb_kim | 100.16 | 0.52 | 0.27 | 1.00 |
| price_z | 60 | lb_keogh | **33.16** | **0.97** | 0.75 | 1.00 |
| ret_1d | 20 | full_dtw | **12.37** | 0.00 | – | 1.00 |
| ret_1d | 20 | lb_kim | 141.69 | 0.29 | 0.40 | 1.00 |
| ret_1d | 20 | lb_keogh | 50.41 | 0.79 | 0.69 | 1.00 |
| ret_1d | 40 | full_dtw | **31.33** | 0.00 | – | 1.00 |
| ret_1d | 40 | lb_kim | 195.09 | 0.07 | 0.31 | 1.00 |
| ret_1d | 40 | lb_keogh | 132.05 | 0.42 | 0.64 | 1.00 |
| ret_1d | 60 | full_dtw | **60.41** | 0.00 | – | 1.00 |
| ret_1d | 60 | lb_kim | 220.18 | 0.02 | 0.24 | 1.00 |
| ret_1d | 60 | lb_keogh | 189.17 | 0.25 | 0.60 | 1.00 |

**ตัวหนา** = วิธีที่เร็วที่สุดใน representation และ length เดียวกัน

---

## 3. ผลสรุปสำคัญ

1. **ความถูกต้อง 100%**: ทั้ง 300 query ได้ top-1 และ top-k ตรงกับ `full_dtw` ทั้งหมด (`top1_same_as_full_dtw = 1.0`, `topk_overlap = 1.0`) ยืนยันว่าการ prune ไม่ทำให้คำตอบเปลี่ยน
2. **`lb_keogh` ชนะจริงบน price_z ที่ window ยาว**:
   - L40: เร็วขึ้น **1.33×** เทียบ full_dtw
   - L60: เร็วขึ้น **2.07×** (pruning rate 96.9%, tightness 0.75)
3. **`lb_kim` ช้ากว่า full_dtw ทุกกรณีที่รันนี้**: แม้ LB time จะแทบเป็น 0 (0.2–0.5 ms) แต่ tightness ต่ำ (0.24–0.47) ทำให้ต้อง DTW ต่อมากเกินไป + มี overhead ของการ sort bound
4. **`ret_1d` ยากต่อการ prune**:
   - pruning rate ของ lb_keogh ตกจาก 0.79 (L20) เหลือ 0.25 (L60)
   - `full_dtw` ชนะด้าน runtime ทุก length เพราะผลตอบแทนรายวันแกว่งมาก โครงสร้างน้อย
5. **Winner counts (จาก `outputs/analysis/query_runtime_winner_counts_v1.csv`)**:
   - price_z L60: lb_keogh ชนะ 50/50 query
   - price_z L40: lb_keogh ชนะ 47/50
   - ret_1d ทั้ง 3 length: full_dtw ชนะ 50/50

---

## 4. ส่วนต่อขยายจากเปเปอร์ (extensions)

| method | representation | length | avg runtime (ms) | pruning rate | tightness | note |
|---|---|---|---:|---:|---:|---|
| lb_keogh | price_z | 60 | 33.16 | 0.97 | 0.75 | baseline ของ extension |
| **lb_new** | price_z | 60 | 80.65 | **0.977** | **0.76** | prune ละเอียดกว่าเล็กน้อย แต่แพงกว่า |
| **lb_keogh_ea** | price_z | 60 | **7.99** | 0.97 | – | เร็วสุด (~4× เทียบ lb_keogh ปกติ) |

**insight**:
- `lb_new` ยืนยันประเด็นในเปเปอร์: tightness ที่สูงขึ้นไม่ได้แปลว่า runtime ดีขึ้นเสมอ ต้องดูต้นทุนของการคำนวณ LB ด้วย
- `lb_keogh_ea` (LB_Kim cascade + LB_Keogh พร้อม early abandoning ตาม UCR Suite) เป็นการรวมไอเดีย 2 อย่างจากเปเปอร์ section 3.1.2 และให้ผลที่ดีที่สุดในกรณี price_z L60

---

## 5. ตัวอย่างเชิงปฏิบัติ: ค้นหา "window ที่คล้ายกันของ AMZN"

สมมติเราเป็นนักลงทุนที่อยากหาว่า **AMZN ช่วง 60 วันล่าสุด เคยมีพฤติกรรมราคาที่คล้ายกันในอดีตที่ไหนบ้าง**

- **Query**: `AMZN_US_price_z_L60_01187_01246` (AMZN 60 วัน index 1187–1246)
- **Corpus**: 22,976 window จากหุ้น 20 ตัว ช่วง 5 ปี (ตัด trivial match แล้ว)
- **คำตอบที่ทั้ง 3 วิธีเห็นตรงกัน**: `AMZN_US_price_z_L60_00246_00305`
  - คือ **AMZN ช่วง index 246–305** (ต้นกราฟของ 5 ปีนี้)
  - DTW distance = **1.4548**

### เทียบ 3 วิธีบน query เดียวกันนี้

| method | runtime (ms) | DTW ที่ยังต้องรัน | pruning rate | tightness |
|---|---:|---:|---:|---:|
| full_dtw | 72.55 | 22,976 | 0.000 | – |
| lb_kim | 52.21 | 5,074 | 0.779 | 0.28 |
| **lb_keogh** | **46.55** | **452** | **0.980** | **0.76** |

**ตีความ**:
- `lb_keogh` คัด candidate เหลือเพียง ~2% ก่อนที่จะคำนวณ DTW จริง และยังคงเลือก match ตัวเดียวกัน
- Runtime ลดลง 36% เทียบ full_dtw สำหรับ query เดียว
- ถ้าต้องการรันหลายหมื่น query ต่อวัน (เช่นระบบ screening), ผลรวมเวลาประหยัดนี้มีนัยสำคัญจริง

---

## 6. บทสรุปตรง criteria

| เกณฑ์ (น้ำหนัก) | สรุปโดยย่อจากผลรันจริง |
|---|---|
| Problem Definition & Clarity (15%) | กำหนดโจทย์ "ประเมินประสิทธิผลของ DTW lower bounds บนข้อมูลหุ้น" ชัดเจน scope ล็อกใน `config.yaml` |
| Technical Correctness (20%) | 300 query ทั้งหมดได้ top-1 และ top-k ตรงกับ full_dtw; ไม่มี bound violation (`max_bound_violation = 0`); validator ทุกตัวผ่าน |
| Use of Course Concepts (20%) | DTW (constrained), LB_Kim, LB_Keogh (cascaded), z-normalization, rolling windows, trivial-match rule — ครบตามเนื้อหาวิชา |
| Originality / Contribution (15%) | `efficiency_score = pruning_rate / lb_runtime_ms`, representation คู่ (price_z กับ ret_1d), ตลาด US + TH, extension 2 ตัวจากเปเปอร์ |
| Analysis & Insight (20%) | แยกแนวคิด "prune เยอะ ≠ เร็วจริง" ออกจาก "เร็วจริง" ผ่าน runtime tradeoff summary + winner counts; อธิบายว่าทำไม ret_1d จึง prune ยาก |
| Presentation (10%) | มีทั้ง report ภาษาไทย/อังกฤษ, schema template, manifest, case study ที่ traceable ย้อนกลับได้ |

---

## 7. การเปรียบเทียบเชิง runtime (ขึ้นกับวันที่รัน)

ตัวเลข runtime ทั้งหมดในหัวข้อ 2–5 คือ **snapshot** ของการรันเมื่อ **2026-04-18** ค่าเหล่านี้จะเปลี่ยนในการรันครั้งถัดไปเพราะ:

1. **JIT compilation**: numba compile ฟังก์ชัน DTW/LB ครั้งแรก ทำให้ query แรกของการรันแต่ละครั้งช้ากว่าที่ควร (เห็นชัดที่ `lb_keogh_ea price_z L20 = 103.92 ms` ซึ่ง median ต่ำกว่ามาก)
2. **OS scheduling / background load**: PC ทั่วไปมี process อื่นรันพร้อมกัน ทำให้ runtime มี variance ~10–30%
3. **Data drift**: `yfinance` อาจปรับ historical prices ย้อนหลัง ทำให้ dataset ต่างไปเล็กน้อยระหว่างการรัน

**ตัวเลขที่ไม่ขึ้นกับเครื่อง** (deterministic สำหรับ dataset เดียวกัน):

- `pruning_rate`, `avg_lb_tightness`, `top1_same_as_full_dtw`, `topk_overlap_with_full_dtw`
- `n_candidates_pruned`, `n_candidates_evaluated`
- `efficiency_score` (depend on runtime ทำให้ไม่ deterministic แต่ "ratio" ระหว่าง method ใกล้เคียงกันข้ามการรัน)

ดังนั้นเมื่อ cite ผล ให้ใช้ pruning rate / tightness เป็น main numbers และให้ runtime เป็น supporting evidence พร้อมบอก hardware และวันที่รัน

---

## 8. ไฟล์ผลลัพธ์ที่อ้างอิง

- `outputs/query_results_v1.csv` — ผลรายคิวรีของทุกวิธี
- `outputs/method_summary_v1.csv` — ผลเฉลี่ยต่อ (method, representation, length)
- `outputs/case_study_manifest_v1.csv` — case study ที่เลือก
- `outputs/analysis/runtime_tradeoff_summary_v1.csv` — ใครเร็วที่สุดต่อกลุ่ม
- `outputs/analysis/query_runtime_winner_counts_v1.csv` — จำนวน query ที่แต่ละวิธีชนะ
- `outputs/extensions/lb_new_summary_v1.csv`, `outputs/extensions/lb_keogh_ea_summary_v1.csv` — ผล extension
