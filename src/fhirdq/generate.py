"""Generate synthetic FHIR-style NDJSON (Patient, Condition, Encounter).

All data is fake. Defects are seeded deliberately and recorded in manifest.json,
so tests can assert that every defect is caught and that clean data raises no alarms.
"""
from __future__ import annotations

import argparse
import copy
import json
import random
from datetime import date, datetime, timedelta
from pathlib import Path

GIVEN = ["Asha", "Ben", "Carlos", "Dina", "Eli", "Farah", "Gus", "Hana", "Ivan", "Jia",
         "Kofi", "Lena", "Mateo", "Nia", "Omar", "Priya", "Quinn", "Rosa", "Sam", "Tara"]
FAMILY = ["Adams", "Baker", "Chen", "Diaz", "Evans", "Foster", "Garcia", "Hughes", "Ito", "Jones",
          "Khan", "Lopez", "Moore", "Nguyen", "Ortiz", "Patel", "Quinn", "Reyes", "Singh", "Turner"]
GENDERS = ["male", "female", "other", "unknown"]
ICD10 = ["E11.9", "I10", "J45.909", "M54.5", "K21.9", "F32.9", "N39.0", "E78.5", "G47.33", "J02.9"]
BAD_CODES = ["XYZ", "123.4", "e11.9", "E1199999"]

# check_name -> number of defects to seed
DEFECTS = {
    "patient_missing_birth_date": 4,
    "patient_invalid_gender": 3,
    "patient_future_birth_date": 2,
    "patient_duplicate": 5,
    "condition_invalid_icd10": 4,
    "condition_orphan_patient": 6,
    "encounter_end_before_start": 3,
}


def generate(out_dir, n_patients: int = 200, seed: int = 42, seed_defects: bool = True) -> dict:
    rng = random.Random(seed)
    n = {k: (v if seed_defects else 0) for k, v in DEFECTS.items()}
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    # ---- patients -------------------------------------------------------
    patients = []
    for i in range(n_patients):
        patients.append({
            "resourceType": "Patient",
            "id": f"p{i:04d}",
            "name": [{"family": rng.choice(FAMILY), "given": [rng.choice(GIVEN)]}],
            "gender": rng.choice(GENDERS),
            "birthDate": (date(1940, 1, 1) + timedelta(days=rng.randint(0, 29000))).isoformat(),
        })

    total = sum(n[k] for k in ("patient_missing_birth_date", "patient_invalid_gender",
                               "patient_future_birth_date", "patient_duplicate"))
    picks = iter(rng.sample(range(n_patients), total))

    def take(k):
        return [next(picks) for _ in range(k)]

    for i in take(n["patient_missing_birth_date"]):
        del patients[i]["birthDate"]
    for i, bad in zip(take(n["patient_invalid_gender"]), ["M", "femlae", "unknwn", "x"]):
        patients[i]["gender"] = bad
    for i in take(n["patient_future_birth_date"]):
        patients[i]["birthDate"] = (date.today() + timedelta(days=rng.randint(30, 900))).isoformat()
    clones = []
    for k, i in enumerate(take(n["patient_duplicate"])):
        clone = copy.deepcopy(patients[i])
        clone["id"] = f"p{n_patients + k:04d}"
        clones.append(clone)

    # ---- conditions -----------------------------------------------------
    conditions = []
    for p in patients:
        for _ in range(rng.randint(1, 3)):
            conditions.append({
                "resourceType": "Condition",
                "id": f"c{len(conditions):05d}",
                "subject": {"reference": f"Patient/{p['id']}"},
                "code": {"coding": [{"system": "http://hl7.org/fhir/sid/icd-10-cm",
                                     "code": rng.choice(ICD10)}]},
                "onsetDateTime": (date(2000, 1, 1) + timedelta(days=rng.randint(0, 9000))).isoformat(),
            })
    cidx = iter(rng.sample(range(len(conditions)),
                           n["condition_invalid_icd10"] + n["condition_orphan_patient"]))
    for i, bad in zip([next(cidx) for _ in range(n["condition_invalid_icd10"])], BAD_CODES):
        conditions[i]["code"]["coding"][0]["code"] = bad
    for k in range(n["condition_orphan_patient"]):
        conditions[next(cidx)]["subject"]["reference"] = f"Patient/missing-{k:03d}"

    # ---- encounters -----------------------------------------------------
    encounters = []
    for p in patients:
        start = datetime(2020, 1, 1) + timedelta(minutes=rng.randint(0, 2_000_000))
        end = start + timedelta(minutes=rng.randint(30, 300))
        encounters.append({
            "resourceType": "Encounter",
            "id": f"e{len(encounters):05d}",
            "subject": {"reference": f"Patient/{p['id']}"},
            "period": {"start": start.isoformat(), "end": end.isoformat()},
        })
    for i in rng.sample(range(len(encounters)), n["encounter_end_before_start"]):
        period = encounters[i]["period"]
        period["end"] = (datetime.fromisoformat(period["start"]) - timedelta(hours=1)).isoformat()

    # ---- write ----------------------------------------------------------
    def write(name, rows):
        (out / f"{name}.ndjson").write_text("\n".join(json.dumps(r) for r in rows) + "\n")

    write("patient", patients + clones)
    write("condition", conditions)
    write("encounter", encounters)
    (out / "manifest.json").write_text(json.dumps(n, indent=2))
    return n


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", default="data/raw")
    ap.add_argument("--patients", type=int, default=200)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--clean", action="store_true", help="generate with no seeded defects")
    args = ap.parse_args()
    manifest = generate(args.out, args.patients, args.seed, seed_defects=not args.clean)
    print(f"Wrote synthetic data to {args.out}\nSeeded defects: {manifest}")
