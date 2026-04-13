# Contributing

This project is a reproducible research codebase. Keep changes small, documented, and tied to the locked v1 scope unless a new project version is explicitly introduced.

## Before Editing

Read these files first:

1. `docs/PRD_v2.md`
2. `docs/Plan_v2.md`
3. `config.yaml`
4. `schemas/data_output_schema_templates.md`
5. `docs/starter_readme.md`
6. `AGENTS.md`

## Change Rules

- Preserve `price_z` as the primary representation.
- Preserve `ret_1d` as the secondary representation.
- Preserve `full_dtw` as the baseline.
- Keep v1 lower bounds limited to `lb_kim` and `lb_keogh`.
- Keep `efficiency_score` as the main originality metric.
- Do not change CSV schemas unless the matching template files and schema documentation are updated in the same change.
- Do not commit generated `data/*.csv` or `outputs/` artifacts.

## Validation

After data-pipeline changes:

```powershell
python src/data_pipeline.py
python src/validate_data_outputs.py
```

After evaluation-pipeline changes:

```powershell
python src/evaluation_pipeline.py --query-limit-per-group 1 --output-dir outputs_smoke
```

Run the full evaluation before reporting final results:

```powershell
python src/evaluation_pipeline.py
```
