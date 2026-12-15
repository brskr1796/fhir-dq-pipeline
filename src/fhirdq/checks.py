"""Data quality checks. Each check is a SQL query returning the ids of failing records."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Check:
    name: str
    table: str
    severity: str  # "error" blocks downstream use, "warn" is reported only
    description: str
    sql: str


CHECKS = [
    Check("patient_missing_birth_date", "silver_patient", "error",
          "Patient has no (or unparseable) birth date",
          "SELECT id FROM silver_patient WHERE birth_date IS NULL"),
    Check("patient_invalid_gender", "silver_patient", "error",
          "Gender is not a valid FHIR administrative-gender code",
          "SELECT id FROM silver_patient "
          "WHERE gender IS NULL OR gender NOT IN ('male','female','other','unknown')"),
    Check("patient_future_birth_date", "silver_patient", "error",
          "Birth date is in the future",
          "SELECT id FROM silver_patient WHERE birth_date > current_date"),
    Check("patient_duplicate", "silver_patient", "warn",
          "Same name, gender and birth date under a different id (extra copies are flagged)",
          "SELECT id FROM ("
          "  SELECT id, row_number() OVER ("
          "    PARTITION BY lower(family), lower(given), gender, birth_date ORDER BY id) AS rn"
          "  FROM silver_patient WHERE birth_date IS NOT NULL"
          ") WHERE rn > 1"),
    Check("condition_invalid_icd10", "silver_condition", "error",
          "Condition code does not match ICD-10-CM format",
          "SELECT id FROM silver_condition "
          "WHERE code IS NULL OR NOT regexp_matches(code, '^[A-Z][0-9][0-9A-Z](\\.[0-9A-Z]{1,4})?$')"),
    Check("condition_orphan_patient", "silver_condition", "error",
          "Condition references a patient that does not exist",
          "SELECT c.id FROM silver_condition c "
          "LEFT JOIN silver_patient p ON c.patient_id = p.id WHERE p.id IS NULL"),
    Check("encounter_end_before_start", "silver_encounter", "error",
          "Encounter ends before it starts",
          "SELECT id FROM silver_encounter WHERE end_ts < start_ts"),
]
