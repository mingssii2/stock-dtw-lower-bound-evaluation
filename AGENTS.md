# AGENTS.md

## Project goal
Build a reproducible project for:
**Comparing the Effectiveness of Lower Bound Methods for Similarity Search in Stock Time Series**

## Locked decisions
- Primary representation: `price_z`
- Secondary representation: `ret_1d`
- Baseline method: `full_dtw`
- Lower bounds allowed in v1: `lb_kim`, `lb_keogh`
- Main originality component: `efficiency_score`
- Optional extension: `adaptive_selector`

## Trivial match rule
- exclude exact self-match
- exclude same-ticker windows overlapping the query by more than 50% of the window length
- allow same-ticker non-overlapping windows

## Workflow rules
Read before coding:
1. `docs/PRD_v2.md`
2. `docs/Plan_v2.md`
3. `config.yaml`
4. `schemas/data_output_schema_templates.md`
5. `docs/starter_readme.md`

Do not change CSV schemas unless templates are updated too.
