"""What is inside the database: tables, views, columns and keys, read from the database itself.

The descriptions live in the SQL files as ``COMMENT ON``. The data dictionary, the diagram and the
web explorer are all written from here, so they cannot describe a column that no longer exists.
"""

from __future__ import annotations

from dataclasses import dataclass

import duckdb

from planning_db.database import DOMAINS, LOAD_ORDER, scalar

MARTS: tuple[str, ...] = (
    "executed_activity",
    "subject_timeline",
    "subject_balance",
    "activity_month",
    "pnl_month",
    "capacity_month",
    "plan_vs_actual",
    "unit_labor",
    "business_days",
)


@dataclass(frozen=True)
class Column:
    """A column, its role in the keys and what it means."""

    name: str
    data_type: str
    is_key: bool
    references: str | None
    description: str

    @property
    def kind(self) -> str:
        """Short name of the type: ``decimal`` instead of ``DECIMAL(12,2)``."""
        return self.data_type.split("(")[0].lower()


@dataclass(frozen=True)
class Relation:
    """A table or a view."""

    name: str
    domain: str
    description: str
    rows: int
    columns: tuple[Column, ...]

    @property
    def is_view(self) -> bool:
        """Is it a view of the ``mart`` schema?"""
        return self.name.startswith("mart.")


@dataclass(frozen=True)
class ForeignKey:
    """A reference between two tables."""

    table: str
    columns: tuple[str, ...]
    parent: str


def foreign_keys(con: duckdb.DuckDBPyConnection) -> list[ForeignKey]:
    """Every foreign key, in table order."""
    rows = con.execute(
        """
        SELECT table_name, constraint_column_names, referenced_table
        FROM duckdb_constraints()
        WHERE constraint_type = 'FOREIGN KEY'
        """
    ).fetchall()
    keys = [ForeignKey(table, tuple(columns), parent) for table, columns, parent in rows]
    return sorted(keys, key=lambda k: (LOAD_ORDER.index(k.table), k.columns))


def _primary_keys(con: duckdb.DuckDBPyConnection) -> dict[str, set[str]]:
    rows = con.execute(
        "SELECT table_name, constraint_column_names FROM duckdb_constraints() "
        "WHERE constraint_type = 'PRIMARY KEY'"
    ).fetchall()
    return {table: set(columns) for table, columns in rows}


def _descriptions(con: duckdb.DuckDBPyConnection) -> dict[str, str]:
    rows = con.execute(
        """
        SELECT table_name, comment FROM duckdb_tables() WHERE NOT internal
        UNION ALL
        SELECT schema_name || '.' || view_name, comment FROM duckdb_views() WHERE NOT internal
        """
    ).fetchall()
    return {name: comment or "" for name, comment in rows}


def _columns(con: duckdb.DuckDBPyConnection) -> list[tuple[str, str, str, str]]:
    """Table, column, type and comment of every column."""
    rows = con.execute(
        """
        SELECT schema_name, table_name, column_name, data_type, comment
        FROM duckdb_columns() WHERE NOT internal ORDER BY schema_name, table_name, column_index
        """
    ).fetchall()
    return [
        (table if schema == "main" else f"{schema}.{table}", column, data_type, comment or "")
        for schema, table, column, data_type, comment in rows
    ]


def read_catalog(con: duckdb.DuckDBPyConnection) -> list[Relation]:
    """Tables by domain, then the views."""
    primary = _primary_keys(con)
    parents: dict[tuple[str, str], str] = {}
    for key in foreign_keys(con):
        for column in key.columns:
            # A column can be in two keys; the one-column reference is the most useful to show.
            if (key.table, column) not in parents or len(key.columns) == 1:
                parents[key.table, column] = key.parent
    descriptions = _descriptions(con)
    columns: dict[str, list[Column]] = {}
    for table, name, data_type, comment in _columns(con):
        is_key = name in primary.get(table, ())
        column = Column(name, data_type, is_key, parents.get((table, name)), comment)
        columns.setdefault(table, []).append(column)

    names = [(table, domain) for domain, tables in DOMAINS.items() for table in tables]
    names += [(f"mart.{view}", "Marts") for view in MARTS]
    return [
        Relation(
            name=name,
            domain=domain,
            description=descriptions[name],
            rows=scalar(con, f"SELECT count(*) FROM {name}"),
            columns=tuple(columns[name]),
        )
        for name, domain in names
    ]
