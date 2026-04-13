# ทฤษฎีและเนื้อหาที่เกี่ยวข้อง

## Time-Series Similarity Search

Time-series similarity search คือการค้นหา series หรือ subsequence ที่มีรูปร่างใกล้เคียงกับ query มากที่สุด ในโปรเจกต์นี้ series คือ rolling windows ของราคาหุ้นและ return รายวัน การค้นหาไม่ได้ทำนายอนาคต แต่เปรียบเทียบรูปแบบของช่วงเวลาในอดีต

## Representation

`price_z` เป็น representation หลัก โดยนำ adjusted close ในแต่ละ window มา z-normalize ภายใน window นั้นเอง วิธีนี้ลดผลของระดับราคาที่ต่างกันระหว่างหุ้น และเน้น shape ของการเคลื่อนไหว

`ret_1d` เป็น representation รอง โดยใช้ daily return เพื่อดูพฤติกรรมการเปลี่ยนแปลงวันต่อวัน Representation นี้มัก noise สูงกว่า `price_z` และอาจทำให้ lower bound แน่นน้อยลงในบางกรณี

การเพิ่มหุ้นไทยเข้า dataset ไม่เปลี่ยนทฤษฎีของ representation เพราะ `price_z` normalize ต่อ window และ `ret_1d` เป็น return series อยู่แล้ว จึงลดปัญหาระดับราคาและสกุลเงินที่ต่างกันระหว่าง US/TH ได้ในระดับ representation

## Rolling Windows

ข้อมูล time series ถูกแบ่งเป็น rolling windows ความยาว `20`, `40`, และ `60` วัน แต่ละ window เก็บ metadata เช่น ticker, date range, index range และ split role (`candidate` หรือ `query`) การไม่ลบ same-ticker windows ตั้งแต่ขั้น preprocessing ช่วยให้ evaluation stage สามารถใช้ trivial-match rule ได้อย่างชัดเจนและตรวจสอบย้อนกลับได้

## Dynamic Time Warping

DTW วัดระยะห่างระหว่าง series สองเส้นโดยอนุญาตให้เวลา warp ได้ จึงเหมาะกับ shape matching ที่ pattern อาจเกิดเร็วหรือช้าต่างกันเล็กน้อย ข้อเสียคือคำนวณแพงเมื่อเทียบกับ Euclidean distance

ใน v1 นี้ `full_dtw` ใช้ constrained DTW ด้วย Sakoe-Chiba radius `ceil(0.10 * window_length)` เพื่อกำหนดกรอบ warping ให้ชัดเจนและทำให้การใช้ LB_Keogh ถูกต้องกับกรอบเดียวกัน

## Lower Bounds

Lower bound คือค่าระยะห่างขั้นต่ำที่รับประกันว่าไม่เกิน DTW distance จริง ถ้า lower bound ของ candidate แย่กว่าค่า top-k ปัจจุบัน candidate นั้นสามารถถูก prune ได้โดยไม่ต้องคำนวณ DTW เต็ม

`lb_kim` ใช้ข้อมูลตำแหน่งง่าย เช่น endpoints จึงคำนวณเร็วมาก แต่ bound มักหลวมกว่า

`lb_keogh` สร้าง envelope รอบ query ด้วย warping radius แล้ววัดว่า candidate หลุด envelope มากแค่ไหน วิธีนี้มัก tight กว่า `lb_kim` แต่มีต้นทุนสูงกว่า

โปรเจกต์นี้ใช้ two-way LB_Keogh cascade:

```text
max(LB_Keogh(candidate, query), LB_Keogh(query, candidate))
```

เหตุผลคือ LB_Keogh มีความไม่สมมาตร การใช้ทั้งสองทิศทางทำให้ bound แน่นขึ้นโดยยังคงเป็น lower bound ที่ถูกต้อง

## Trivial-Match Rule

Similarity search บน rolling windows ต้องระวัง trivial matches เพราะ windows ที่อยู่ติดกันใน ticker เดียวกันมัก overlap สูงและคล้ายกันโดยธรรมชาติ กฎที่ใช้คือ:

- ตัด exact self-match
- ตัด same-ticker windows ที่ overlap กับ query มากกว่า 50% ของ window length
- อนุญาต same-ticker windows ที่ overlap ไม่เกิน threshold หรือไม่ overlap

กฎนี้ทำใน evaluation stage เพราะเป็น retrieval policy ไม่ใช่ data cleaning policy

## Metrics

`runtime_ms`: เวลารัน method ต่อ query

`pruning_rate`: สัดส่วน candidate ที่ถูกตัดก่อนคำนวณ DTW

`top1_same_as_full_dtw`: lower-bound method คืน top-1 ตรงกับ baseline หรือไม่

`topk_overlap_with_full_dtw`: overlap ของ top-k set เทียบกับ baseline

`lb_tightness_mean`: ค่าเฉลี่ยของ lower bound distance เทียบกับ DTW distance

`efficiency_score`: metric originality หลักของโปรเจกต์ นิยามเป็น:

```text
avg_pruning_rate / max(avg_lb_runtime_ms, 1e-12)
```

ค่าป้องกัน `1e-12` ใช้เพื่อหลีกเลี่ยง divide-by-zero ในกรณี lower-bound runtime เป็นศูนย์จาก resolution ของ timer

## Paper ที่ใช้เป็น reference

Paper:

Yuqi Luo, Zhiyu Gong, Renqing He, Liming Yang, Xiaochun Yang, Haibin Yuan, and Xiaodong Liu. **An algorithm for improving lower bounds in dynamic time warping**. Expert Systems With Applications 279 (2025) 127405. DOI: `10.1016/j.eswa.2025.127405`

คุณค่าหลักของ paper คือการชี้ให้เห็นว่า lower-bound research ไม่ได้วัดแค่ว่า bound ถูกต้องหรือไม่ แต่ต้องดูทั้ง pruning power, tightness, และ runtime overhead เพราะ lower bound ที่แน่นขึ้นอาจไม่คุ้มถ้าคำนวณแพงเกินไป

การขยาย dataset เป็น 20 stocks ที่รวม US/TH เป็น dataset robustness improvement ไม่ใช่การเพิ่ม lower-bound method ใหม่ แต่ช่วยทดสอบแนวคิดจาก paper ว่า pruning, tightness และ runtime overhead ยังควรถูกวัดร่วมกันเมื่อข้อมูลมีความหลากหลายขึ้น

## ส่วนที่โปรเจกต์นำมาใช้

- ใช้แนวคิด lower bound เป็น pruning stage ก่อน DTW
- ใช้ pruning rate และ bound tightness เป็นแกนวิเคราะห์หลัก
- ให้ความสำคัญกับ runtime overhead ของ lower bound
- ใช้ constrained DTW ให้สอดคล้องกับ LB_Keogh envelope
- ใช้แนวคิดว่า LB_Keogh มีทิศทาง จึงเพิ่ม two-way cascade เป็น improvement ที่ยังอยู่ใน scope
- ทดลอง `LB_New` เป็น extension แยก เพื่อดูว่า lower bound ที่ tight ขึ้นคุ้มกับ runtime overhead หรือไม่
- ทดลอง cascading + early abandoning on-the-fly เป็น extension แยก โดยใช้ `LB_Kim` ก่อน `LB_Keogh` เพื่อลด runtime ของ lower-bound screening

## ส่วนที่ไม่ได้ใช้

- ไม่ implement PDTW plugin จาก paper
- ไม่เพิ่ม `LB_New`, `LB_Petitjean`, หรือ `LB_Webb` เข้า main v1 schema
- ไม่ใช้ UCR classification benchmark
- ไม่ทำ parameter search ขนาดใหญ่
- ไม่เปลี่ยนงานเป็น forecasting หรือ trading

หมายเหตุ: หลังจาก v1 หลักเสร็จ มีการเพิ่ม `LB_New` เป็น analysis-only extension ใน `outputs/extensions/` แต่ยังไม่ถือเป็น lower bound หลักของ v1 เพราะ locked scope หลักยังคงเป็น `lb_kim` และ `lb_keogh`

อีก extension ที่ควรใช้ใน analysis คือ `LB_Keogh EA` เพราะนำ insight จาก paper เรื่อง early abandoning มาใช้โดยยังรักษา exact top-k ได้ ผล sample ชี้ว่าลด runtime ได้มากกว่า `LB_New` และเล่าเชิง algorithmic optimization ได้ชัดเจนกว่า

## ทำไมการใช้ paper แบบนี้เหมาะกับ final project

Paper ให้กรอบคิดสำหรับอธิบายคุณค่าของ lower bounds ในเชิง algorithmic efficiency ส่วนโปรเจกต์นี้นำแนวคิดนั้นมาปรับกับ stock windows และวัดด้วย schema ที่ reproducible จุดเด่นของงานคือไม่ได้อ้างว่าเสนอ lower bound ใหม่ระดับ SOTA แต่สร้าง evaluation pipeline ที่ตรวจสอบได้ และมี originality ผ่าน `efficiency_score` กับการวิเคราะห์ trade-off ระหว่าง pruning, tightness, runtime และ representation
