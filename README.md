# FHIR Data Quality Pipeline

A small, tested data pipeline for **synthetic** FHIR-style healthcare data. It loads raw JSON into a
bronze layer, flattens it into typed silver tables, and runs automated data quality checks.
No real patient data is used anywhere (no PHI).

```
generate.py  ->  data/raw/*.ndjson  ->  bronze_*  ->  silver_*  ->  dq_results / dq_failures
 (fake data         (raw FHIR JSON)    (as-is JSON)   (typed SQL)    (check outcomes)
  + seeded defects)
```

## Quick start

```bash
pip install duckdb pytest          # or: uv sync --extra dev
export PYTHONPATH=src              # Windows PowerShell: $env:PYTHONPATH="src"

python -m fhirdq.generate          # writes data/raw/*.ndjson + manifest.json
python -m fhirdq.pipeline          # builds warehouse.duckdb and prints the check report
pytest                             # 11 tests
```

The pipeline exits with code 1 when any error-level check fails. That is intended: the generated data
contains deliberate defects.

## What it checks

| Check | Severity | Defects seeded |
|---|---|---|
| patient_missing_birth_date | error | 4 |
| patient_invalid_gender | error | 3 |
| patient_future_birth_date | error | 2 |
| patient_duplicate | warn | 5 |
| condition_invalid_icd10 | error | 4 |
| condition_orphan_patient | error | 6 |
| encounter_end_before_start | error | 3 |

## How the tests work

- Each seeded defect count is written to `manifest.json`; tests assert each check finds **exactly** that many.
- A second dataset generated with **no defects** must produce zero failures (catches false positives).
- Generation is deterministic (seeded), so results are reproducible.

## Explore the results

```python
import duckdb
con = duckdb.connect("warehouse.duckdb")
con.sql("SELECT * FROM dq_results ORDER BY failed_count DESC").show()
con.sql("""
  SELECT f.check_name, p.* FROM dq_failures f
  JOIN silver_patient p ON p.id = f.record_id
  WHERE f.check_name LIKE 'patient_%'
""").show()
```

## Roadmap (suggested next weeks)

1. Replace the generator with real Synthea FHIR output (flatten Bundles).
2. Add more resources (Observation, MedicationRequest) and checks (value ranges, code-system validity).
3. Move to Postgres/Snowflake, add dbt models and tests.
4. Orchestrate with Airflow, run `pytest` in GitHub Actions.
5. Add a Claude API layer that explains failing records in plain English (with an evaluation set).
6. Document HIPAA considerations: de-identification, access control, audit logging.

## Limitations

- Checks are simplified. The ICD-10 check validates **format**, not whether a code actually exists.
- Synthetic data is cleaner and simpler than real-world feeds.
