"""Run every SQL file with DuckDB and save each result to reports/tables/sql_*.csv."""
import os
import re
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
QUERY_FILES = ["02_business_questions.sql", "03_unit_economics.sql", "04_experiment.sql"]


def labelled_queries(path):
    """Split a file into {label: (title, sql)} using the '-- Q1: title' comment lines."""
    parts = re.split(r"^-- ([QUE]\d+): (.*)$", path.read_text(), flags=re.M)
    return {parts[i]: (parts[i + 1], parts[i + 2].strip()) for i in range(1, len(parts), 3)}


def connect():
    os.chdir(ROOT)      # the SQL uses paths relative to the project root
    con = duckdb.connect()
    con.execute((ROOT / "sql" / "01_cleaning.sql").read_text())
    return con


def run(con=None):
    con = con or connect()
    out_dir = ROOT / "reports" / "tables"
    out_dir.mkdir(parents=True, exist_ok=True)
    results = {}
    for name in QUERY_FILES:
        for label, (title, sql) in labelled_queries(ROOT / "sql" / name).items():
            results[label] = con.execute(sql).df()
            results[label].to_csv(out_dir / f"sql_{label}.csv", index=False)
            if __name__ == "__main__":
                print(f"\n{label}: {title}\n{results[label].to_string(index=False)}")
    return results


if __name__ == "__main__":
    sys.exit(0 if run() else 1)
