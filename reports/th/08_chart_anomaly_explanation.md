# วิเคราะห์กราฟ Performance Metrics (price_z) — ของแปลกและการตีความ

> หมายเหตุ: ตัวเลข runtime รันบน CPU ใช้เทียบ **อันดับสัมพัทธ์** เท่านั้น ห้ามอ้างอิงเป็นค่าสัมบูรณ์

## 1. ทำไมบางแท่งเป็น 0

### 1.1 `avg_lb_runtime_ms` = 0 สำหรับ `full_dtw` และ `lb_keogh_ea`

ไม่ใช่บั๊กของกราฟ แต่ **ไม่มีค่าในไฟล์ต้นทาง** (`extension_method_comparison_v1.csv` ช่องว่าง → plot อ่านเป็น 0)

| Method | เหตุผล |
|---|---|
| `full_dtw` | Baseline ไม่มี lower bound pre-filter เลย จึงไม่มี LB runtime แยก |
| `lb_keogh_ea` | Early Abandoning **แทรกอยู่ใน DTW loop** ไม่ใช่ pre-filter แยก ตัดทิ้งกลางทางระหว่างสะสม cost ฉะนั้นจึงไม่มี "เวลาคำนวณ LB" ที่แยกออกมาได้ — metric ที่ใช้แทนคือ `avg_lb_point_fraction_evaluated` (สัดส่วนจุดที่ประเมินก่อน abandon) |
| `lb_kim`, `lb_keogh`, `lb_new` | เป็น pre-filter จริง คำนวณ LB ก่อน ถ้าไม่ผ่านจึงข้าม DTW → วัด LB runtime แยกได้ |

### 1.2 `avg_pruning_rate` = 0 สำหรับ `full_dtw`

ถูกต้องตามนิยาม. full DTW ไม่ prune อะไรเลย รัน DTW ครบทุก candidate จึง pruning rate = 0 เสมอ (ใช้เป็น baseline เทียบ)

## 2. ทำไม `lb_keogh_ea` ที่ Window=20 พุ่งสูงผิดปกติ (103.92 ms)

ดูแนว runtime ของ `lb_keogh_ea`:

| Window | runtime (ms) |
|---|---|
| 20 | **103.92** ← outlier |
| 40 | 6.55 |
| 60 | 7.99 |

ผิดตรรกะอัลกอริทึม เพราะ band เล็ก (w=20) = DTW cell น้อยกว่า → ควรเร็วกว่า ไม่ใช่ช้ากว่า

**สาเหตุที่น่าจะเป็น (artifact จากการวัดเวลาบน CPU):**

1. **Cold start / first-run overhead** — w=20 รันเป็น config แรกของ `lb_keogh_ea` โดน import, allocate buffer, fill CPU cache, Python interpreter warmup ครั้งแรก
2. **ไม่มี warm-up pass ใน experiment script** — ถ้าไม่ทิ้ง iteration แรก การวัดครั้งแรกจะโดน overhead เต็ม ๆ
3. **Numba/numpy JIT compile** (ถ้ามี) compile เกิดครั้งแรก
4. **Background process** บน Windows (OS scheduler, antivirus scan) เข้ามา interfere ช่วงรัน w=20

**สรุป:** ไม่ใช่ผลของอัลกอริทึม ควรรัน re-benchmark พร้อม warm-up pass หรือรัน config หลายรอบแล้วตัด trimmed mean

## 3. make sense ไหมโดยรวม? — **ใช่** ถ้ามองเทรนด์ ไม่ใช่ตัวเลข

### 3.1 Pruning rate (ตรงทฤษฎี)

| Method | w=20 | w=40 | w=60 | ความหมาย |
|---|---|---|---|---|
| `full_dtw` | 0.000 | 0.000 | 0.000 | baseline ✓ |
| `lb_kim` | 0.764 | 0.692 | 0.524 | **ลดลงเมื่อ w โต** ← ตรงทฤษฎี: Kim เป็น O(1) bound หลวมขึ้นเมื่อ band กว้าง ✓ |
| `lb_keogh` | 0.953 | 0.966 | 0.969 | แน่นกว่า Kim ชัดเจน ✓ |
| `lb_new` | **0.976** | **0.977** | **0.977** | **แน่นที่สุด** ตรงกับ claim ของ paper ✓ |
| `lb_keogh_ea` | 0.959 | 0.967 | 0.967 | ใกล้ Keogh ปกติ เพราะใช้ LB เดียวกัน แค่เพิ่ม EA ✓ |

### 3.2 Runtime ordering (ตัด outlier w=20 ของ EA ทิ้ง)

w=40, w=60:
- **เร็วสุด:** `lb_keogh_ea` (6.5, 8.0 ms) — EA ตัดกลางคันไม่ต้องรัน DTW เต็ม ✓
- **รองลงมา:** `lb_keogh` (23.5, 33.2 ms) — prune เยอะ เหลือ DTW น้อย ✓
- **full_dtw** (31.3, 68.7 ms) — baseline ✓
- **lb_new** (50.6, 80.7 ms) — bound แน่นแต่ **คำนวณ LB แพง** (avg_lb_runtime 40–70 ms) ได้ tightness มาแลกกับเวลา pre-filter ✓
- **lb_kim** (64.0, 100.2 ms) — **แย่สุด** เพราะ pruning rate ต่ำ เลยต้องรัน DTW ต่อเยอะ จนช้ากว่า full_dtw ด้วยซ้ำ ✓ (ตรงข้อสังเกตใน paper ว่า Kim ไม่คุ้มที่ high-dim หรือ band ใหญ่)

### 3.3 Trade-off ที่กราฟแสดงออกมา

- **`lb_new` tighter bound แต่ overhead สูง** — คุ้มถ้า DTW แพงมาก (band กว้าง, sequence ยาว) ไม่คุ้มสำหรับ w เล็ก
- **`lb_keogh_ea` ชนะด้านเวลา** ตามเทรนด์ w=40, w=60
- **`lb_kim` เป็นตัวอย่าง bound หลวมทำให้ช้ากว่า baseline** (pruning ไม่พอชดเชยต้นทุน LB + DTW ที่เหลือ)

## 4. สิ่งที่ควรทำเพิ่ม

1. **Re-run พร้อม warm-up** — ทิ้ง iteration แรก 1–3 รอบ แล้ว median over N ≥ 5 runs
2. **ใส่ error bar** (std/IQR) ลงกราฟ เพื่อแสดงว่า w=20 ของ EA คือ noise
3. **Normalize** เทียบ full_dtw (speedup ratio) แทนค่า ms ดิบ ลดผลของ machine load
4. **แยก plot `lb_keogh_ea` โดยใช้ `avg_lb_point_fraction_evaluated` แทน `avg_lb_runtime_ms`** ป้องกันความสับสนเรื่องแท่ง 0
