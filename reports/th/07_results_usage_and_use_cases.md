# การใช้งานผลลัพธ์และตัวอย่างใช้งานจริง

เอกสารนี้เป็น **final documentation** ที่อธิบายว่าผลลัพธ์จากโปรเจกต์นี้ "เอาไปใช้ทำอะไรได้บ้าง" ตอบคำถามว่าผล pruning rate, tightness, runtime ของ DTW lower bounds แปลเป็น real-world value อย่างไร

---

## 1. สรุปสิ่งที่ได้จากโปรเจกต์

ในมุมวิศวกรรม โปรเจกต์นี้ส่งมอบ:

1. **DTW similarity-search engine** ที่ correctness-checked แล้วใน main run ปัจจุบัน 3,000/3,000 queries (top-1/top-k ตรงกับ full_dtw)
2. **Benchmark ของ 5 วิธี** บน dataset เดียวกัน: `full_dtw`, `lb_kim`, `lb_keogh`, `lb_new`, `lb_keogh_ea`
3. **Reproducible pipeline** (seed-locked, schema-locked) พร้อม zip สำหรับ analysis team
4. **Decision rule** ว่าควรใช้ LB ตัวไหนในสถานการณ์ไหน (ดูหัวข้อ 4)

> **หมายเหตุ**: runtime ms ขึ้นกับวันที่รัน/เครื่อง แต่ **pruning rate** และ **bound tightness** เป็น deterministic (ไม่เปลี่ยนระหว่างการรันถ้า dataset เดียวกัน)

---

## 2. ผล CSV หลัก ใช้ตอบคำถามอะไร

| CSV | ใช้ตอบ | ตัวอย่าง insight |
|---|---|---|
| `method_summary_v1.csv` | "method ไหนเร็ว/prune ได้ดีในแต่ละ representation × length" | `lb_keogh` prune ~97% บน price_z L60 |
| `query_results_v1.csv` | "ผลรายคิวรี + คำนวณ distribution / outlier" | ดู top-k ทั้ง 5 อันดับต่อ query ได้ |
| `runtime_tradeoff_summary_v1.csv` | "fastest overall ตาม wall-clock runtime" | แยก "prune ได้เยอะ" ออกจาก "เร็วจริง" |
| `query_runtime_winner_counts_v1.csv` | "method ไหนชนะกี่ query ใน 500 main-run queries ของแต่ละกลุ่ม" | ใช้ยืนยันว่า average ไม่โดน outlier ครอบงำ |
| `case_study_manifest_v1.csv` | "เลือก query ไหนมาเล่าใน slides" | Query + top candidate ที่ lb_keogh prune ได้ดีและ match ตรง full_dtw |
| `extension_method_comparison_v1.csv` | "appendix: paper extensions ปรับปรุงได้แค่ไหน" | `lb_keogh_ea` เร็วกว่า `lb_keogh` ~4× บน price_z L40/L60 |
| `windows_v1.csv` | "plot series ของ window ได้จริง" | ใช้ `series_json` วาดกราฟ query vs candidate |

---

## 3. การแปลผลแบบรวดเร็ว (cheat sheet)

```text
ถ้าเป้าหมายคือ "prune ให้ได้มากที่สุด" (ลดจำนวน DTW ที่ต้องทำจริง)
  → เลือก lb_keogh (หรือ lb_new ใน appendix)

ถ้าเป้าหมายคือ "เร็วที่สุดตาม wall-clock runtime"
  → ดู runtime_tradeoff_summary_v1.csv
  → ใน run ปัจจุบัน: lb_keogh ชนะใน price_z L40/L60, full_dtw ชนะใน ret_1d ทุก length

ถ้าต้องการ "ลด latency ต่อ query ใน production-like setting"
  → พิจารณา lb_keogh_ea (extension) เพราะใช้ early abandoning
  → ระวัง: warmup cost ของ numba JIT ในคอลแรก

ถ้าข้อมูลเป็น return series (noisy)
  → LB ทุกตัวจะ prune ได้น้อย (pruning rate ต่ำ)
  → ในหลายกรณี full_dtw เร็วกว่า เพราะ LB overhead > benefit
```

---

## 4. Real-world use cases

### 4.1 Pattern discovery สำหรับนักวิเคราะห์เชิงเทคนิค (technical analyst)

**สถานการณ์**: นักวิเคราะห์สังเกตว่า AMZN 60 วันล่าสุดมี pattern แปลก อยากรู้ว่า "เคยมี pattern แบบนี้เกิดขึ้นที่ไหน" ใน 5 ปีล่าสุดของ universe หุ้น 20 ตัว

**วิธีใช้**:
1. เลือก query window จาก `windows_v1.csv` (เช่น `AMZN_US_price_z_L60_01187_01246`)
2. รัน similarity search — pipeline รัน `lb_keogh` prune candidate จาก 22,976 เหลือ ~452 (~2%)
3. DTW เหลือเฉพาะ candidate ที่ LB ไม่ได้ตัดออก → ได้ top-5 ที่คล้ายที่สุด
4. ใช้ `series_json` จาก `windows_v1.csv` plot query vs top candidate

**ตัวอย่างที่เกิดขึ้นจริงในโปรเจกต์**: AMZN 60 วัน index 1187–1246 ⟶ match กับ AMZN 60 วัน index 246–305 (DTW distance = 1.45) ดู [reports/th/06_actual_run_analysis.md](06_actual_run_analysis.md) section 5

**ประโยชน์**: ช่วยหาการ self-similarity ของหุ้นเอง หรือ cross-ticker analogs ได้เร็วกว่า full DTW ~2× บน price_z L60

### 4.2 Screening ระบบที่ต้อง query หลายหมื่นครั้งต่อวัน

**สถานการณ์**: ระบบ stock screening ที่รับ query แบบ "หา window ที่คล้ายกับ template A, B, C" วันละ 10,000 query

**วิธีใช้**:
- `full_dtw` 10,000 × ~68 ms ≈ 680 sec (~11 นาที)
- `lb_keogh` 10,000 × ~33 ms ≈ 330 sec (~5.5 นาที)
- `lb_keogh_ea` (extension, ถ้าใช้): ~7–8 ms บน L60 → ~70–80 sec (~1 นาที)

**ประโยชน์**: ประหยัดเวลา compute ~80–90% โดย retrieval ยัง exact เทียบ full_dtw ดังนั้นถ้าระบบ scale ใหญ่ extension `lb_keogh_ea` ที่รวม cascade + early abandoning คุ้มกว่าการใช้ `lb_keogh` ปกติ

### 4.3 Research baseline สำหรับ paper หรือ academic work

**สถานการณ์**: นักวิจัยต้องการ benchmark LB method ใหม่เทียบกับ state-of-the-art

**วิธีใช้**:
1. Drop-in algorithm ใหม่ใน `evaluation_pipeline.py` (pattern เหมือน `lb_kim_batch`)
2. รัน pipeline — ผลจะอยู่ใน `query_results_v1.csv` และ `method_summary_v1.csv` โดย schema ตรงกับ original
3. เทียบ pruning rate, tightness, runtime, efficiency_score กับ 3 วิธี baseline ที่มีอยู่แล้ว
4. ถ้า algorithm ใหม่ violate bound จะตรวจจับได้ด้วย `max_bound_violation > 0` ทันที

**ประโยชน์**: ได้ reproducible benchmark บน real-market data (ไม่ใช่ UCR archive เฉยๆ) ที่มี bound-validation อัตโนมัติ

### 4.4 การเรียนการสอน (course project demonstration)

**สถานการณ์**: อาจารย์หรือ TA ต้องการสอน "ทำไม lower bound ถึงสำคัญสำหรับ DTW" ด้วยตัวอย่างที่ concrete

**วิธีใช้**:
- ใช้ `reports/th/04_theory_and_paper.md` เป็น theory backbone
- ใช้ `reports/th/06_actual_run_analysis.md` เป็น empirical evidence
- ใช้ `case_study_manifest_v1.csv` เลือก query 2–3 อันมา plot ให้เห็นว่า:
  - LB บอกอะไร (lower bound curve)
  - candidate ที่โดน prune หน้าตาเป็นยังไง
  - candidate ที่ผ่าน LB และเป็น true top-1 หน้าตาเป็นยังไง

**ประโยชน์**: student เห็นว่า pruning rate 97% ไม่ใช่ตัวเลขลอยๆ แต่ทำให้คำตอบยังถูกต้อง 100%

### 4.5 Regime detection / historical analog analysis

**สถานการณ์**: นักเศรษฐศาสตร์หรือนักวิเคราะห์ macro อยากรู้ว่าช่วงปัจจุบันคล้าย "regime" ไหนในอดีต

**วิธีใช้**:
1. ตั้ง window ปัจจุบัน (เช่น SET index 60 วันล่าสุด) เป็น query
2. รัน search บน corpus ที่เป็น index หรือ sector ETF
3. analyze top-5 matches — ถ้าส่วนใหญ่เป็นช่วงก่อน crisis หรือช่วง recovery แสดงว่า regime ปัจจุบันคล้าย
4. ใช้ `ret_1d` representation ถ้าอยากเน้นโครงสร้าง return แทนระดับราคา

**ข้อควรระวัง**: ใน v1 corpus เป็นหุ้นรายตัว 20 ตัว ไม่ใช่ index — ต้อง customize `config.yaml` ถ้าจะใช้จริง

---

## 5. Misuse ที่ควรหลีกเลี่ยง

1. **ห้ามใช้เป็น trading signal โดยตรง**: similarity ในอดีตไม่การันตีอนาคต ตัว top-1 match ไม่ใช่ "สัญญาณซื้อ"
2. **อย่าเทียบ runtime ms ข้ามเครื่อง**: ใช้ pruning rate และ tightness ในการเทียบระหว่างโปรเจกต์ ไม่ใช่ ms
3. **อย่าเปลี่ยน `efficiency_score` ให้รวม full runtime**: มันถูก define เป็น pruning/lb_runtime เท่านั้น ถ้าต้องการ wall-clock speedup ให้ดู `runtime_tradeoff_summary`
4. **อย่าเทียบ `lb_new` กับ `lb_keogh` ด้วย runtime เดียว**: tight กว่าไม่ได้แปลว่าเร็วกว่า ต้องดู efficiency_score ด้วย
5. **อย่าใช้ extension (`lb_new`, `lb_keogh_ea`) เป็น main result**: ตัวเหล่านี้อยู่ใน `outputs/extensions/` และเป็น appendix เท่านั้น ไม่อยู่ใน locked v1 schema

---

## 6. Checklist สำหรับทีม analysis

1. ✅ อ่าน `reports/th/00_analysis_start_here.md` ก่อน
2. ✅ โหลด `method_summary_v1.csv` ทำตารางหลัก
3. ✅ โหลด `runtime_tradeoff_summary_v1.csv` แยก "prune เยอะ" กับ "เร็วจริง"
4. ✅ ใช้ `query_results_v1.csv` ทำ boxplot/histogram ของ runtime และ pruning
5. ✅ join `query_results_v1.csv` กับ `windows_v1.csv` เพื่อ plot case study
6. ✅ ใช้ `extension_method_comparison_v1.csv` ใน appendix เท่านั้น
7. ✅ cite ตัวเลข pruning/tightness แทน runtime absolute; ถ้า cite runtime ต้องบอก hardware + วันที่รัน

---

## 7. Workflow ต่อยอด (ถ้าจะขยาย)

- **เพิ่ม ticker universe**: แก้ `config.yaml` เพิ่ม `tickers` แล้วรัน `data_pipeline.py` → `evaluation_pipeline.py` ใหม่ ทุก schema ยังเหมือนเดิม
- **ขยาย representation**: เพิ่ม representation ใน `config.yaml` (เช่น `log_ret`, `volatility`) แต่ต้องอัปเดต `validate_data_outputs.py` ให้ตรวจ invariant ของ representation ใหม่
- **Ensemble LBs**: รัน `lb_kim` cascade ก่อน `lb_keogh` แล้ว early abandon (คือ pattern ของ `lb_keogh_ea` ที่เขียนไว้แล้ว — ใช้เป็น reference)
- **เพิ่ม dataset อื่นนอกเหนือจากหุ้น**: pipeline ไม่ผูกกับ yfinance ลึก เพียงแค่ data source ต้อง produce `prices_features_v1.csv` schema เดียวกัน
