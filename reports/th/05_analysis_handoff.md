# Analysis Handoff

เอกสารนี้เป็น handoff เพิ่มเติมสำหรับทีม analysis

ถ้าต้องการเริ่มแบบเร็ว ให้อ่านไฟล์เดียวก่อน:

- `reports/th/00_analysis_start_here.md`

ไฟล์ CSV outputs ไม่อยู่ใน GitHub โดยตรง ให้รับจาก `artifacts/analysis_package_v1.zip` ที่สร้างด้วย:

```powershell
python src/package_analysis_outputs.py
```

## สถานะล่าสุด

- Dataset ปัจจุบันมี 20 stocks: US 10 ตัวและ TH 10 ตัว
- Data source คือ `yfinance` เท่านั้น
- Main v1 methods คือ `full_dtw`, `lb_kim`, `lb_keogh`
- Paper-inspired extensions คือ `lb_new` และ `lb_keogh_ea`
- Main CSV schemas ยังล็อกตาม template เดิม
- Extension outputs แยกไว้ใน `outputs/extensions/` และไม่ปนกับ main v1 schema
- Runtime tradeoff outputs แยกไว้ใน `outputs/analysis/` เพื่อใช้หา fastest method overall

## Inputs หลักสำหรับ Analysis

Main v1 outputs:

- `outputs/method_summary_v1.csv`: ตารางสรุปหลักสำหรับ report
- `outputs/query_results_v1.csv`: รายละเอียดระดับ query สำหรับ distribution/outlier/case study
- `outputs/window_length_summary_v1.csv`: เปรียบเทียบผลตาม window length
- `outputs/representation_summary_v1.csv`: เปรียบเทียบ `price_z` กับ `ret_1d`
- `outputs/case_study_manifest_v1.csv`: query ที่เลือกไว้สำหรับ case studies

Runtime analysis outputs:

- `outputs/analysis/runtime_tradeoff_summary_v1.csv`: หา fastest overall method และ speedup เทียบ `full_dtw`
- `outputs/analysis/query_runtime_winner_counts_v1.csv`: นับว่า method ใด runtime ต่ำที่สุดระดับ query บ่อยแค่ไหน

Data outputs:

- `data/data_manifest_v1.csv`: ตรวจ coverage ของ 20 tickers
- `data/window_manifest_v1.csv`: ตรวจจำนวน query/candidate windows
- `data/windows_v1.csv`: ใช้ join metadata และ plot `series_json`
- `data/prices_features_v1.csv`: ใช้ plot adjusted close/returns

Extension outputs:

- `outputs/extensions/extension_method_comparison_v1.csv`: ตารางเปรียบเทียบ main methods กับ extensions บน query sample เดียวกัน
- `outputs/extensions/lb_new_summary_v1.csv`: สรุป `LB_New`
- `outputs/extensions/lb_keogh_ea_summary_v1.csv`: สรุป `LB_Keogh EA`

## Analysis Priority

1. สรุป main result จาก `method_summary_v1.csv`
2. เปรียบเทียบ `price_z` vs `ret_1d`
3. เปรียบเทียบ window length `20`, `40`, `60`
4. เพิ่ม market coverage: US vs TH โดย join `query_results_v1.csv` กับ `data/windows_v1.csv`
5. เพิ่ม fastest overall analysis จาก `outputs/analysis/`
6. ใช้ `extension_method_comparison_v1.csv` เป็น appendix เพื่อเล่า paper-inspired improvement
7. เลือก case studies จาก `case_study_manifest_v1.csv`

## Recommended Figures

- Average pruning rate by method
- Average runtime by method
- Efficiency score by method/window length
- `price_z` vs `ret_1d` grouped bars
- US vs TH query-market comparison
- Fastest method overall by representation/window length
- Query-level runtime winner counts
- Extension comparison: `lb_keogh` vs `lb_new` vs `lb_keogh_ea`
- Case-study line plot: query window vs best retrieved candidate

## Key Interpretation

Main v1:

- `lb_keogh` prune มากกว่า `lb_kim`
- `lb_kim` ถูกกว่าแต่ bound หลวมกว่า
- top-1/top-k agreement กับ `full_dtw` ยังเป็น `1.0`
- fastest overall ต้องดู `outputs/analysis/` เพราะ pruning สูงไม่ได้แปลว่า wall-clock runtime เร็วกว่าเสมอ

Paper extension:

- `LB_New` tight/prune มากกว่าเล็กน้อย แต่ lower-bound runtime สูงกว่า
- `LB_Keogh EA` เป็น extension ที่ควรเน้น เพราะ runtime ต่ำกว่า `lb_keogh` มากใน sample เดียวกัน โดยยังรักษา top-k agreement

## Commands

```powershell
python src/data_pipeline.py
python src/validate_data_outputs.py
python src/evaluation_pipeline.py
python src/lb_extension_experiment.py
python src/lb_keogh_ea_experiment.py
python src/runtime_tradeoff_analysis.py
python src/build_extension_comparison.py
```
