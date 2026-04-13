# Data And Output Schema Templates

## Data Pipeline Outputs

- `prices_raw_v1.csv`
- `prices_features_v1.csv`
- `windows_v1.csv`
- `data_manifest_v1.csv`
- `window_manifest_v1.csv`

## Evaluation Pipeline Outputs

- `query_results_v1.csv`
- `method_summary_v1.csv`
- `window_length_summary_v1.csv`
- `representation_summary_v1.csv`
- `case_study_manifest_v1.csv`

## Locked Originality Metric

```text
efficiency_score = fraction_of_dtw_computations_avoided / lower_bound_runtime_ms
```

## Method Notes

- `full_dtw` คือ constrained DTW ด้วย Sakoe-Chiba radius ที่กำหนดจาก window length
- `lb_kim` ใช้ endpoint lower-bound screening
- `lb_keogh` ใช้ cascaded two-way LB_Keogh screening และยังคงใช้ method label เป็น `lb_keogh`
- ห้ามเปลี่ยน schema ของ CSV outputs เว้นแต่ template CSV ที่เกี่ยวข้องถูก update ด้วย
