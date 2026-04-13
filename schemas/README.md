# Schema Contracts

This directory contains the locked CSV schema contracts for generated data and evaluation outputs.

- `data_output_schema_templates.md`: schema overview and method notes
- `*_template.csv`: authoritative CSV headers for each generated artifact

Pipeline validation reads these files directly. Do not change an output schema unless the matching template and documentation are updated in the same change.
