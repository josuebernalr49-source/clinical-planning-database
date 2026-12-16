"""Build the DuckDB database: schema, data, integrity constraints and marts."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from decimal import Decimal
from importlib.resources import files
from pathlib import Path
from typing import Any

import duckdb
import numpy as np
import pandas as pd

from planning_db import __version__
from planning_db.calendars import build_calendars, calendar_table
from planning_db.config import AS_OF, HORIZON_END, PLAN_VERSIONS, BuildConfig
from planning_db.finance import headcount, price_list, required_fte, role_costs, time_standards
from planning_db.generate import simulate_operation
from planning_db.months import days_to_months, month_start, months_to_dates
from planning_db.planning import build_plans
from planning_db.reference import load_reference, load_truth
from planning_db.subjects import build_units

log = logging.getLogger(__name__)

# Written in an old file format on purpose, so DBeaver, Power BI and older clients can open it.
FILE_FORMAT = "v1.2.0"
# Load order: every table comes after the tables it references.
LOAD_ORDER: tuple[str, ...] = (
    "settings",
    "site",
    "location",
    "calendar",
    "sponsor",
    "study",
    "study_site",
    "cohort",
    "activity_type",
    "activity",
    "appointment_status",
    "subject_state",
    "scenario",
    "role",
    "subject",
    "appointment",
    "plan_version",
    "plan_activity",
    "activity_price",
    "time_standard",
    "role_cost",
    "headcount",
)
# Tables that reference themselves: parents are inserted before their children.
SELF_REFERENCES: dict[str, str] = {"study": "parent_study", "subject": "mother_subject_id"}
# Which part of the business each table belongs to (used by the documentation and the explorer).
DOMAINS: dict[str, tuple[str, ...]] = {
    "Operations": ("subject", "appointment"),
    "Planning": ("plan_version", "plan_activity", "scenario"),
    "Finance": ("activity_price",),
    "Staffing": ("role", "time_standard", "role_cost", "headcount"),
    "Reference": (
        "settings",
        "site",
        "location",
        "calendar",
        "sponsor",
        "study",
        "study_site",
        "cohort",
        "activity_type",
        "activity",
        "appointment_status",
        "subject_state",
    ),
}


@dataclass(frozen=True)
class BuildReport:
    """What was built and how long it took."""

    path: Path | None
    rows: dict[str, int]
    seconds: float

    @property
    def total_rows(self) -> int:
        """Rows in all the tables."""
        return sum(self.rows.values())


def sql_files(folder: str) -> list[tuple[str, str]]:
    """Name and text of the packaged SQL files of a folder, in name order."""
    root = files("planning_db").joinpath("sql", *folder.split("/"))
    found = [item for item in root.iterdir() if item.name.endswith(".sql")]
    return [(item.name, item.read_text(encoding="utf-8")) for item in sorted(found, key=str)]


def read_report(con: duckdb.DuckDBPyConnection, name: str) -> pd.DataFrame:
    """Answer of a query that only the reports use (``sql/extracts/reports``)."""
    return con.execute(dict(sql_files("extracts/reports"))[f"{name}.sql"]).df()


def _settings(config: BuildConfig) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "as_of_date": [AS_OF],
            "cutoff_month": [month_start(config.cutoff_month)],
            "horizon_end": [HORIZON_END],
            "scale": [config.scale],
            "seed": [config.seed],
            "generator_version": [__version__],
        }
    )


def _plan_versions() -> pd.DataFrame:
    rows = [
        (
            v.version_id,
            v.version_type,
            v.published_on,
            f"{v.first_month}-01",
            f"{v.last_month}-01",
            v.method,
            v.price_growth,
            v.is_current,
            v.description,
        )
        for v in PLAN_VERSIONS
    ]
    columns = [
        "version_id",
        "version_type",
        "published_on",
        "first_month",
        "last_month",
        "enrollment_method",
        "assumed_price_growth",
        "is_current",
        "description",
    ]
    return pd.DataFrame(rows, columns=columns)


def generate_tables(config: BuildConfig) -> dict[str, pd.DataFrame]:
    """Every base table as a data frame, keyed by its name."""
    reference, truth = load_reference(), load_truth()
    calendars = build_calendars(reference["site"], reference["holiday"], reference["site_closure"])
    operation = simulate_operation(reference, calendars, config, truth)
    units = build_units(reference, calendars)
    plans = build_plans(units, operation.enrollment, reference, config, truth)
    calendar = calendar_table(calendars)
    standards = time_standards(reference, truth)
    needed = required_fte(operation.appointments, standards, calendar, reference)
    staff = headcount(needed, config, truth)

    calendar["month"] = months_to_dates(days_to_months(calendar["calendar_date"].to_numpy()))
    contracts = reference["study_site"].assign(
        contracted_subjects=lambda d: np.maximum(
            (d["contracted_subjects"] * config.scale).round().astype(int), 1
        )
    )
    return {
        "settings": _settings(config),
        "site": reference["site"],
        "location": reference["location"].drop(columns="visit_share"),
        "calendar": calendar,
        "sponsor": reference["sponsor"],
        "study": reference["study"],
        "study_site": contracts,
        "cohort": reference["cohort"].drop(columns="enrollment_share"),
        "activity_type": reference["activity_type"],
        "activity": reference["activity"].drop(
            columns=["base_price_usd", "base_variable_cost_usd", "time_profile"]
        ),
        "appointment_status": reference["appointment_status"],
        "subject_state": reference["subject_state"],
        "scenario": reference["scenario"],
        "role": reference["role"].drop(columns="base_monthly_cost_usd"),
        "subject": operation.subjects,
        "appointment": operation.appointments,
        "plan_version": _plan_versions(),
        "plan_activity": plans.assign(month=months_to_dates(plans["month"])),
        "activity_price": price_list(reference, truth),
        "time_standard": standards,
        "role_cost": role_costs(reference, truth),
        "headcount": staff.assign(month=months_to_dates(staff["month"])),
    }


def create_schema(con: duckdb.DuckDBPyConnection) -> None:
    """Create the empty tables with their keys, checks and comments."""
    for name, text in sql_files("schema"):
        log.debug("Running %s", name)
        con.execute(text)
    _describe_references(con)


def _describe_references(con: duckdb.DuckDBPyConnection) -> None:
    """Give a reference without its own comment the description of the key it points to."""
    for table in LOAD_ORDER:  # parents go first, so a description travels down several tables
        rows = con.execute(
            """
            SELECT own.column_name, arg_min(target.comment, len(key.constraint_column_names))
            FROM (
                SELECT
                    *,
                    unnest(constraint_column_names) AS child,
                    unnest(referenced_column_names) AS parent
                FROM duckdb_constraints()
                WHERE constraint_type = 'FOREIGN KEY' AND table_name = ?
            ) AS key
            JOIN duckdb_columns() AS own
                ON own.table_name = key.table_name AND own.column_name = key.child
            JOIN duckdb_columns() AS target
                ON target.table_name = key.referenced_table AND target.column_name = key.parent
            WHERE own.comment IS NULL
            GROUP BY own.column_name
            """,
            [table],
        ).fetchall()
        for column, comment in rows:
            text = comment.replace("'", "''")
            con.execute(f"COMMENT ON COLUMN {table}.{column} IS '{text}'")


def create_marts(con: duckdb.DuckDBPyConnection) -> None:
    """Create (or replace) the views that answer the business questions."""
    con.execute("CREATE SCHEMA IF NOT EXISTS mart")
    for name, text in sql_files("marts"):
        log.debug("Running %s", name)
        con.execute(text)


def load_tables(con: duckdb.DuckDBPyConnection, tables: dict[str, pd.DataFrame]) -> dict[str, int]:
    """Insert the tables in dependency order; the constraints reject any broken row."""
    rows = {}
    for name in LOAD_ORDER:
        frame = tables[name]
        con.register("incoming", frame)
        parent = SELF_REFERENCES.get(name)
        conditions = [f"{parent} IS NULL", f"{parent} IS NOT NULL"] if parent else ["TRUE"]
        for condition in conditions:
            con.execute(f"INSERT INTO {name} BY NAME SELECT * FROM incoming WHERE {condition}")
        con.unregister("incoming")
        rows[name] = len(frame)
        log.info("%-24s %12s rows", name, f"{len(frame):,}")
    return rows


def build_database(path: str | Path | None, config: BuildConfig | None = None) -> BuildReport:
    """Generate the data and write the DuckDB file (replacing it), or build it in memory.

    Args:
        path: Target file. ``None`` only checks that the build works.
        config: Scale and seed.
    """
    config = config or BuildConfig()
    started = time.perf_counter()
    target = Path(path) if path is not None else None
    if target is not None:
        target.parent.mkdir(parents=True, exist_ok=True)
        for old in (target, target.with_name(target.name + ".wal")):
            old.unlink(missing_ok=True)
    con = duckdb.connect(
        str(target) if target else ":memory:",
        config={"storage_compatibility_version": FILE_FORMAT},
    )
    try:
        rows = populate(con, config)
    finally:
        con.close()
    return BuildReport(target, rows, time.perf_counter() - started)


def populate(con: duckdb.DuckDBPyConnection, config: BuildConfig) -> dict[str, int]:
    """Create the schema, load the generated tables and create the marts in ``con``."""
    tables = generate_tables(config)
    create_schema(con)
    rows = load_tables(con, tables)
    create_marts(con)
    return rows


def scalar(con: duckdb.DuckDBPyConnection, query: str) -> Any:
    """The single value of a one-row, one-column query (decimals become floats)."""
    value = con.execute(query).fetchall()[0][0]
    return float(value) if isinstance(value, Decimal) else value


def open_database(path: str | Path) -> duckdb.DuckDBPyConnection:
    """Open an existing database read-only."""
    target = Path(path)
    if not target.exists():
        raise FileNotFoundError(f"Database not found: {target}. Build it with `planning-db build`")
    return duckdb.connect(str(target), read_only=True)
