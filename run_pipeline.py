"""Rebuild everything from the raw files: clean data, analysis, SQL, charts and reports.

    python run_pipeline.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]

import build_reports  # noqa: E402
import figures  # noqa: E402
import run_sql  # noqa: E402
from zippto import analysis, config as C  # noqa: E402

TABLES = ["log", "by_period", "by_band", "by_city", "by_store", "weekly", "balance", "experiment_results",
          "weekly_effect", "breakeven", "scenarios", "behaviour", "forecast", "forecast_scores", "city_forecasts"]


def main():
    print("Cleaning and analysing...")
    results = analysis.run_all()
    C.TABLES_DIR.mkdir(parents=True, exist_ok=True)
    for name in TABLES:
        results[name].to_csv(C.TABLES_DIR / f"{name}.csv", index=False)
    (C.TABLES_DIR / "answers.json").write_text(json.dumps(results["answers"], indent=2, default=float))
    print("Running SQL...")
    sql_results = run_sql.run()
    print("Drawing charts and writing reports...")
    figures.build(results)
    build_reports.build(results, sql_results)
    print("Done. See reports/ and data/processed/.")


if __name__ == "__main__":
    main()
