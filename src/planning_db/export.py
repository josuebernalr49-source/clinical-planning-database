"""Take the data somewhere else: Parquet, CSV, or the input folders of the sibling projects."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb

from planning_db.database import LOAD_ORDER, scalar, sql_files

FORMATS: dict[str, str] = {
    "parquet": "FORMAT parquet, COMPRESSION zstd, COMPRESSION_LEVEL 19, ROW_GROUP_SIZE 122880",
    "csv": "FORMAT csv, HEADER",
}
# Sort orders that keep related rows together, which makes the files smaller and the scans faster.
SORTED_BY: dict[str, str] = {
    "appointment": "appointment_id",
    "subject": "subject_id",
    "plan_activity": "version_id, scenario, site_code, activity_id, month",
}
# Projects of the same portfolio that can read this network. Each query of sql/extracts/<project>
# writes one file of its input folder.
SIBLINGS: tuple[str, ...] = ("enrollment-scenario-forecast", "workforce-capacity-planner")


def _copy(con: duckdb.DuckDBPyConnection, query: str, path: Path, options: str) -> Path:
    target = path.as_posix().replace("'", "''")
    con.execute(f"COPY ({query.strip()}) TO '{target}' ({options})")
    return path


def export_tables(
    con: duckdb.DuckDBPyConnection,
    folder: str | Path,
    file_format: str = "parquet",
    rows: int | None = None,
) -> list[Path]:
    """Write every table as one file.

    Args:
        con: Open database.
        folder: Target folder (created when missing).
        file_format: ``parquet`` or ``csv``.
        rows: Only the first rows of each table.
    """
    if file_format not in FORMATS:
        raise ValueError(f"Unknown format {file_format!r}; choose one of {tuple(FORMATS)}")
    root = Path(folder)
    root.mkdir(parents=True, exist_ok=True)
    limit = "" if rows is None else f" LIMIT {int(rows)}"
    paths = []
    for table in LOAD_ORDER:
        order = f" ORDER BY {SORTED_BY[table]}" if table in SORTED_BY else ""
        path = root / f"{table}.{file_format}"
        paths.append(_copy(con, f"SELECT * FROM {table}{order}{limit}", path, FORMATS[file_format]))
    return paths


def export_for(con: duckdb.DuckDBPyConnection, project: str, folder: str | Path) -> list[Path]:
    """Write the input folder that a sibling project reads.

    Args:
        con: Open database.
        project: One of ``SIBLINGS``.
        folder: Target folder (created when missing).
    """
    if project not in SIBLINGS:
        raise ValueError(f"Unknown project {project!r}; choose one of {SIBLINGS}")
    root = Path(folder)
    root.mkdir(parents=True, exist_ok=True)
    paths = []
    for name, query in sql_files(f"extracts/{project}"):
        path = root / name.removesuffix(".sql")
        options = FORMATS["csv"] + (", COMPRESSION gzip" if path.suffix == ".gz" else "")
        paths.append(_copy(con, query, path, options))
    if project == "enrollment-scenario-forecast":
        extracted_on = scalar(con, "SELECT as_of_date::VARCHAR FROM settings")
        metadata = root / "metadata.json"
        content = {"extracted_on": extracted_on, "synthetic": True}
        metadata.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8")
        paths.append(metadata)
    return paths
