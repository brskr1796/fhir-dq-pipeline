"""Bronze -> silver -> data quality pipeline on DuckDB."""
from __future__ import annotations

import argparse
from pathlib import Path

import duckdb

from .checks import CHECKS

SILVER_SQL = Path(__file__).resolve().parents[2] / "sql" / "silver.sql"
RESOURCES = ("patient", "condition", "encounter")


def load_bronze(con: duckdb.DuckDBPyConnection, data_dir: Path) -> None:
    """Load raw NDJSON as-is, one JSON document per row, with lineage columns."""
    for res in RESOURCES:
        path = (Path(data_dir) / f"{res}.ndjson").as_posix()
        con.execute(
            f"CREATE OR REPLACE TABLE bronze_{res} AS "
            f"SELECT json AS raw, '{res}.ndjson' AS source_file, current_timestamp AS loaded_at "
            f"FROM read_ndjson_objects('{path}')"
        )


def build_silver(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(SILVER_SQL.read_text())


def run_checks(con: duckdb.DuckDBPyConnection) -> list[dict]:
    con.execute("CREATE OR REPLACE TABLE dq_failures (check_name VARCHAR, record_id VARCHAR)")
    con.execute(
        "CREATE OR REPLACE TABLE dq_results (check_name VARCHAR, table_name VARCHAR, severity VARCHAR, "
        "description VARCHAR, failed_count INTEGER, passed BOOLEAN, run_at TIMESTAMP)"
    )
    results = []
    for chk in CHECKS:
        con.execute(f"INSERT INTO dq_failures SELECT '{chk.name}', id FROM ({chk.sql})")
        failed = con.execute(
            "SELECT count(*) FROM dq_failures WHERE check_name = ?", [chk.name]
        ).fetchone()[0]
        con.execute(
            "INSERT INTO dq_results VALUES (?, ?, ?, ?, ?, ?, current_timestamp)",
            [chk.name, chk.table, chk.severity, chk.description, failed, failed == 0],
        )
        results.append({"check": chk.name, "table": chk.table, "severity": chk.severity,
                        "failed": failed, "passed": failed == 0})
    return results


def run(data_dir, db_path=":memory:") -> list[dict]:
    con = duckdb.connect(str(db_path))
    try:
        load_bronze(con, Path(data_dir))
        build_silver(con)
        return run_checks(con)
    finally:
        con.close()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--data", default="data/raw")
    ap.add_argument("--db", default="warehouse.duckdb")
    args = ap.parse_args()
    results = run(args.data, args.db)
    print(f"{'check':32} {'severity':8} {'failed':>6}  status")
    for r in results:
        print(f"{r['check']:32} {r['severity']:8} {r['failed']:>6}  {'PASS' if r['passed'] else 'FAIL'}")
    bad = [r for r in results if not r["passed"] and r["severity"] == "error"]
    print(f"\n{len(bad)} error-level check(s) failing. Results saved to {args.db} (tables: dq_results, dq_failures).")
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()
