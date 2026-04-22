# สรุปผลการรันจริง (Current Run Analysis)

ไฟล์นี้สรุปผลจาก output ปัจจุบันที่ regenerate ล่าสุด เพื่อใช้เป็นเอกสารอ้างอิงสำหรับ analysis team และการนำเสนอ

> หมายเหตุ: runtime หน่วย ms ขึ้นกับเครื่องและวันที่รัน จึงควรใช้เพื่อเทียบ **อันดับสัมพัทธ์ภายใน run เดียวกัน** เป็นหลัก ส่วน pruning rate, top-1/top-k agreement, และ bound tightness เป็น metric เชิงอัลกอริทึมที่ตีความได้ตรงกว่า

---

## 1. บริบทของผลลัพธ์ชุดปัจจุบัน

- ข้อมูล: หุ้น 20 ตัว (US 10 + TH 10) จาก Yahoo Finance
- representation หลัก: `price_z`
- representation รอง: `ret_1d`
- window length: `20`, `40`, `60`
- วิธีหลักใน locked v1: `full_dtw`, `lb_kim`, `lb_keogh`
- appendix extensions: `lb_new`, `lb_keogh_ea`
- main evaluation ปัจจุบัน: `500` queries ต่อกลุ่ม × `6` กลุ่ม = `3,000` queries
- appendix extension comparison: matched subset `50` queries ต่อกลุ่ม × `6` กลุ่ม = `300` queries

---

## 2. สรุปผลหลักจาก `method_summary_v1.csv`

### 2.1 price_z

| length | method | avg runtime (ms) | pruning rate | LB tightness |
|---|---|---:|---:|---:|
| 20 | full_dtw | **17.60** | 0.000 | – |
| 20 | lb_kim | 66.39 | 0.772 | 0.460 |
| 20 | lb_keogh | 27.23 | **0.960** | **0.764** |
| 40 | full_dtw | 57.47 | 0.000 | – |
| 40 | lb_kim | 124.02 | 0.681 | 0.344 |
| 40 | lb_keogh | **44.89** | **0.965** | **0.756** |
| 60 | full_dtw | 104.53 | 0.000 | – |
| 60 | lb_kim | 151.95 | 0.566 | 0.280 |
| 60 | lb_keogh | **54.80** | **0.968** | **0.758** |

### 2.2 ret_1d

| length | method | avg runtime (ms) | pruning rate | LB tightness |
|---|---|---:|---:|---:|
| 20 | full_dtw | **21.47** | 0.000 | – |
| 20 | lb_kim | 255.06 | 0.239 | 0.368 |
| 20 | lb_keogh | 74.89 | **0.835** | **0.726** |
| 40 | full_dtw | **50.57** | 0.000 | – |
| 40 | lb_kim | 315.63 | 0.059 | 0.279 |
| 40 | lb_keogh | 196.00 | **0.507** | **0.665** |
| 60 | full_dtw | **97.14** | 0.000 | – |
| 60 | lb_kim | 342.59 | 0.025 | 0.231 |
| 60 | lb_keogh | 242.93 | **0.366** | **0.627** |

---

## 3. ข้อสรุปหลักของ main v1

1. ความถูกต้องยังครบ: ทั้ง `lb_kim` และ `lb_keogh` มี `avg_top1_agreement = 1.0` และ `avg_topk_overlap = 1.0` ทุกกลุ่ม
2. `lb_keogh` เป็น lower bound หลักที่ดีที่สุดของ v1:
   - บน `price_z` ที่ L40 และ L60 เร็วกว่า `full_dtw` จริง
   - บน `price_z` ทุกความยาว มี pruning ราว `96–97%`
3. `lb_kim` prune ได้พอสมควรในบางกรณี แต่ bound หลวมเกินไปจนเวลารวมยังแพ้ `full_dtw`
4. `ret_1d` เป็น representation ที่ prune ยากกว่าอย่างชัดเจน:
   - ถึงแม้ `lb_keogh` ยัง prune ได้ดีกว่า `lb_kim`
   - แต่ overhead ของ lower bound ยังสูงกว่า gain จากการลด DTW ทำให้ `full_dtw` เร็วที่สุดทุก length

---

## 4. Runtime tradeoff summary

จาก `outputs/analysis/runtime_tradeoff_summary_v1.csv`

| representation | length | fastest method | best lower bound | interpretation |
|---|---|---|---|---|
| price_z | 20 | `full_dtw` | `lb_keogh` | lower bounds prune เยอะ แต่ overhead ยังมากเกินไปสำหรับ window สั้น |
| price_z | 40 | `lb_keogh` | `lb_keogh` | pruning แปลเป็น wall-clock gain จริง |
| price_z | 60 | `lb_keogh` | `lb_keogh` | pruning แปลเป็น wall-clock gain จริง |
| ret_1d | 20 | `full_dtw` | `lb_keogh` | lower bounds prune ได้ แต่ overhead ดับ gain |
| ret_1d | 40 | `full_dtw` | `lb_keogh` | lower bounds prune ได้ แต่ overhead ดับ gain |
| ret_1d | 60 | `full_dtw` | `lb_keogh` | lower bounds prune ได้ แต่ overhead ดับ gain |

---

## 5. Winner counts

จาก `outputs/analysis/query_runtime_winner_counts_v1.csv`

- `price_z L40`: `lb_keogh` ชนะ `418/500` queries
- `price_z L60`: `lb_keogh` ชนะ `480/500` queries
- `ret_1d` ทั้งสาม length: `full_dtw` ชนะเกือบทั้งหมด (`493/500`, `485/500`, `495/500`)

สิ่งนี้ยืนยันว่า mean runtime ไม่ได้เกิดจาก outlier ไม่กี่ query แต่เป็น pattern ที่ค่อนข้างสม่ำเสมอ

---

## 6. Appendix extensions

การเปรียบเทียบ appendix ใช้ `matched subset` เดียวกัน (`50` queries/group) ผ่าน `outputs/extensions/extension_method_comparison_v1.csv`

### 6.1 price_z matched subset

| method | L20 runtime | L40 runtime | L60 runtime | note |
|---|---:|---:|---:|---|
| full_dtw | 19.45 | 66.39 | 98.15 | baseline บน subset เดียวกัน |
| lb_kim | 75.42 | 146.23 | 163.44 | prune ได้ไม่พอชดเชย overhead |
| lb_keogh | 32.79 | 62.19 | 51.00 | lower bound หลักที่แข็งแรง |
| lb_new | 35.71 | 61.33 | 102.94 | tight กว่าเล็กน้อย แต่ LB runtime สูง |
| lb_keogh_ea | **6.03** | **7.34** | **11.94** | เร็วที่สุดบน subset นี้ |

### 6.2 การตีความ extension

- `lb_new` ให้ pruning สูง แต่ต้นทุน lower-bound phase สูงมาก จึงไม่ใช่ผู้ชนะด้าน wall-clock
- `lb_keogh_ea` เร็วมากบน `price_z` เพราะรวม cascade และ early abandoning เข้าไปใน search loop
- `avg_lb_runtime_ms` ของ `lb_keogh_ea` ต้องตีความเป็น `n/a` ไม่ใช่ `0` เพราะไม่มี pre-filter phase แยก

---

## 7. ข้อแนะนำเวลา cite ผล

1. ถ้าอ้างผลหลักของโปรเจกต์ ให้ใช้อันดับวิธีจาก `method_summary_v1.csv` และ `runtime_tradeoff_summary_v1.csv`
2. ถ้าพูดถึง 5 methods พร้อมกัน ให้บอกชัดว่าเป็น **appendix matched-subset comparison**
3. ถ้าพูดถึง `avg_lb_runtime_ms`, ให้ใช้เฉพาะ `lb_kim`, `lb_keogh`, และ `lb_new`
4. ถ้าพูดถึง `lb_keogh_ea`, ให้ใชั `avg_runtime_ms`, `pruning_rate`, และ `avg_lb_point_fraction_evaluated` แทน

---

## 8. ไฟล์อ้างอิงหลัก

- `outputs/method_summary_v1.csv`
- `outputs/query_results_v1.csv`
- `outputs/analysis/runtime_tradeoff_summary_v1.csv`
- `outputs/analysis/query_runtime_winner_counts_v1.csv`
- `outputs/extensions/extension_method_comparison_v1.csv`
- `outputs/case_study_manifest_v1.csv`
