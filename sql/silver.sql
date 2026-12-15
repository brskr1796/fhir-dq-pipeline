-- Silver layer: flatten raw FHIR JSON (bronze) into typed relational tables.
-- TRY_CAST turns unparseable values into NULL instead of failing the load;
-- the data quality checks then decide what is wrong.

CREATE OR REPLACE TABLE silver_patient AS
SELECT
    json_extract_string(raw, '$.id')                            AS id,
    json_extract_string(raw, '$.name[0].family')                AS family,
    json_extract_string(raw, '$.name[0].given[0]')              AS given,
    json_extract_string(raw, '$.gender')                        AS gender,
    TRY_CAST(json_extract_string(raw, '$.birthDate') AS DATE)   AS birth_date
FROM bronze_patient;

CREATE OR REPLACE TABLE silver_condition AS
SELECT
    json_extract_string(raw, '$.id')                                           AS id,
    replace(json_extract_string(raw, '$.subject.reference'), 'Patient/', '')   AS patient_id,
    json_extract_string(raw, '$.code.coding[0].code')                          AS code,
    TRY_CAST(json_extract_string(raw, '$.onsetDateTime') AS DATE)              AS onset_date
FROM bronze_condition;

CREATE OR REPLACE TABLE silver_encounter AS
SELECT
    json_extract_string(raw, '$.id')                                           AS id,
    replace(json_extract_string(raw, '$.subject.reference'), 'Patient/', '')   AS patient_id,
    TRY_CAST(json_extract_string(raw, '$.period.start') AS TIMESTAMP)          AS start_ts,
    TRY_CAST(json_extract_string(raw, '$.period.end') AS TIMESTAMP)            AS end_ts
FROM bronze_encounter;
