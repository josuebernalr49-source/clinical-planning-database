"""Compare the SQL marts with two independent Python implementations of the same rules.

The database exports its data in the input format of two sibling projects, runs their code, and
compares the results row by row:

* ``enrollment-scenario-forecast``: entry, exit and exit month of every subject.
* ``workforce-capacity-planner``: required FTE by scenario, site, role and month.

    pip install "enrollment-scenario-forecast @ git+https://github.com/josuebernalr49-source/enrollment-scenario-forecast@v1.0.0"
    pip install "workforce-capacity-planner @ git+https://github.com/josuebernalr49-source/workforce-capacity-planner@v1.0.0"
    python scripts/cross_check.py --db output/planning.duckdb
"""

from __future__ import annotations

import argparse
import sys
import tempfile
import time
from pathlib import Path

import duckdb
import pandas as pd
from capacity_planner.config import load_config
from capacity_planner.inputs import load_inputs
from capacity_planner.pipeline import run_plan
from enrollment_forecast.config import RuleConfig
from enrollment_forecast.dataset import load_dataset
from enrollment_forecast.diagnostics import Diagnostics
from enrollment_forecast.subjects import select_measure, subjects_from_dataset

from planning_db.database import open_database
from planning_db.export import export_for

FTE_TOLERANCE = 1e-6


def _month(values: pd.Series) -> pd.Series:
    return pd.to_datetime(values).dt.strftime("%Y-%m").fillna("open")


def _day(values: pd.Series) -> pd.Series:
    return pd.to_datetime(values).dt.strftime("%Y-%m-%d").fillna("open")


def compare_subjects(con: duckdb.DuckDBPyConnection, folder: Path) -> dict[str, float]:
    """Entry and exit of every subject: Python inventory against ``mart.subject_timeline``."""
    export_for(con, "enrollment-scenario-forecast", folder)
    data, rules = load_dataset(folder), RuleConfig()
    started = time.perf_counter()
    subjects = subjects_from_dataset(
        data.activities, data.participants, data.activity_master, data.studies, rules, Diagnostics()
    )
    subjects = select_measure(subjects, rules)
    python_seconds = time.perf_counter() - started
    theirs = pd.DataFrame(
        {
            "subject_id": subjects["participant_id"],
            "entry": _day(subjects["entry_date"]),
            "exit": _day(subjects["exit_date"]),
            "exit_month": subjects["exit_month"].astype(str).replace("NaT", "open").fillna("open"),
        }
    )
    started = time.perf_counter()
    timeline = con.execute("SELECT * FROM mart.subject_timeline").df()
    sql_seconds = time.perf_counter() - started
    ours = pd.DataFrame(
        {
            "subject_id": timeline["subject_id"],
            "entry": _day(timeline["entry_on"]),
            "exit": _day(timeline["exit_on"]),
            "exit_month": _month(timeline["exit_month"]),
        }
    )
    merged = theirs.merge(ours, on="subject_id", how="outer", suffixes=("_py", "_sql"))
    different = sum(
        (merged[f"{name}_py"] != merged[f"{name}_sql"]).astype(int)
        for name in ("entry", "exit", "exit_month")
    )
    return {
        "compared": len(merged),
        "different": int((different > 0).sum()),
        "python_seconds": python_seconds,
        "sql_seconds": sql_seconds,
    }


def compare_fte(con: duckdb.DuckDBPyConnection, folder: Path) -> dict[str, float]:
    """Required FTE by scenario, site, role and month against ``mart.capacity_month``."""
    export_for(con, "workforce-capacity-planner", folder)
    inputs, config = load_inputs(folder), load_config()
    started = time.perf_counter()
    theirs = run_plan(inputs, config).fte_by_site_role()
    python_seconds = time.perf_counter() - started
    started = time.perf_counter()
    ours = con.execute(
        """
        SELECT c.series AS scenario, c.site_code AS site, r.role_name AS role,
               strftime(c.month, '%Y-%m') AS month, c.fte_required AS fte
        FROM mart.capacity_month AS c
        JOIN role AS r ON r.role_id = c.role_id
        WHERE c.series <> 'Actual' AND c.hours > 0
        """
    ).df()
    sql_seconds = time.perf_counter() - started
    keys = ["scenario", "site", "role", "month"]
    theirs = theirs.assign(**{key: theirs[key].astype(str) for key in keys})
    merged = theirs.merge(ours, on=keys, how="outer", suffixes=("_py", "_sql")).fillna(0.0)
    gap = (merged["fte_py"] - merged["fte_sql"]).abs()
    return {
        "compared": len(merged),
        "different": int((gap > FTE_TOLERANCE).sum()),
        "python_seconds": python_seconds,
        "sql_seconds": sql_seconds,
    }


def main() -> int:
    """Run both comparisons; exit code 1 when any row differs."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--db", default="output/planning.duckdb", help="DuckDB file to check")
    args = parser.parse_args()
    con = open_database(args.db)
    failed = False
    print(f"{'Comparison':<34}{'Rows':>9}{'Different':>11}{'Python':>9}{'SQL':>8}")
    with tempfile.TemporaryDirectory() as folder:
        for name, compare in (
            ("Subjects: entry and exit", compare_subjects),
            ("FTE by scenario, site, role, month", compare_fte),
        ):
            result = compare(con, Path(folder) / compare.__name__)
            failed |= result["different"] > 0 or result["compared"] == 0
            print(
                f"{name:<34}{result['compared']:>9,}{result['different']:>11,}"
                f"{result['python_seconds']:>8.2f}s{result['sql_seconds']:>7.2f}s"
            )
    print("DIFFERENT" if failed else "Same numbers in both implementations")
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
