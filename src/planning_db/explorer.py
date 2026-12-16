"""Build the static web explorer: the database, its queries and their answers in one folder.

The page shows the stored answers at once. When the reader runs a query, it loads DuckDB compiled to
WebAssembly, reads the Parquet files of the same folder and executes the SQL in the browser: there
is no server to maintain or to pay for.
"""

from __future__ import annotations

import json
import math
from dataclasses import asdict
from datetime import date, datetime
from decimal import Decimal
from importlib.resources import files
from pathlib import Path
from typing import Any

import duckdb

from planning_db import __version__
from planning_db.catalog import read_catalog
from planning_db.database import LOAD_ORDER, scalar, sql_files
from planning_db.export import export_tables
from planning_db.findings import find
from planning_db.library import AREAS, load_checks, load_questions, run_checks

STATIC_FILES: tuple[str, ...] = (
    "index.html",
    "app.js",
    "charts.js",
    "engine.js",
    "text.js",
    "style.css",
)


def _plain(value: Any) -> Any:
    """A value that JSON can hold: ISO dates, ``null`` instead of NaN."""
    if isinstance(value, datetime | date):
        return value.isoformat()[:10]
    if isinstance(value, Decimal):
        value = float(value)
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


def _answer(con: duckdb.DuckDBPyConnection, sql: str) -> dict[str, Any]:
    cursor = con.execute(sql)
    names = [column[0] for column in cursor.description]
    return {"columns": names, "rows": [[_plain(v) for v in row] for row in cursor.fetchall()]}


def build_catalog(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    """Everything the page needs to know before it loads the database."""
    relations = read_catalog(con)
    tables = [r for r in relations if not r.name.startswith("mart.")]
    failures = {result.check.slug: result for result in run_checks(con)}
    return {
        "version": __version__,
        "as_of": scalar(con, "SELECT as_of_date::VARCHAR FROM settings"),
        "scale": scalar(con, "SELECT scale FROM settings"),
        "total_rows": sum(table.rows for table in tables),
        "load_order": list(LOAD_ORDER),
        "marts": [text for _, text in sql_files("marts")],
        "areas": AREAS,
        "relations": [asdict(relation) for relation in relations],
        "findings": [
            {"question": f.question, "headline": f.headline, "text": f.text} for f in find(con)
        ],
        "questions": [
            {
                "number": q.number,
                "area": q.area,
                "title": q.title,
                "why": q.why,
                "shows": q.shows,
                "chart": {"kind": q.chart.kind, **q.chart.channels},
                "sql": q.sql,
                "answer": _answer(con, q.sql),
            }
            for q in load_questions()
        ],
        "checks": [
            {
                "number": c.number,
                "title": c.title,
                "severity": c.severity,
                "sql": c.sql,
                "failures": failures[c.slug].failures,
            }
            for c in load_checks()
        ],
    }


def build_explorer(con: duckdb.DuckDBPyConnection, folder: str | Path) -> list[Path]:
    """Write the site: page, catalog and one Parquet file per table."""
    root = Path(folder)
    root.mkdir(parents=True, exist_ok=True)
    written = []
    for name in STATIC_FILES:
        target = root / name
        target.write_bytes((files("planning_db") / "web" / name).read_bytes())
        written.append(target)
    catalog = root / "catalog.json"
    text = json.dumps(build_catalog(con), ensure_ascii=False, separators=(",", ":"))
    catalog.write_text(text, encoding="utf-8")
    (root / ".nojekyll").touch()
    return [*written, catalog, *export_tables(con, root / "data")]
