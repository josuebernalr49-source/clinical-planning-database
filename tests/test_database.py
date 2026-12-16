"""The database protects itself: keys, references and allowed values are constraints."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd
import pytest
from fingerprint import fingerprints, stored

from planning_db.catalog import MARTS, foreign_keys, read_catalog
from planning_db.config import BuildConfig
from planning_db.database import (
    DOMAINS,
    LOAD_ORDER,
    build_database,
    generate_tables,
    open_database,
    scalar,
)

BAD_ROWS = {
    "a repeated appointment": "INSERT INTO appointment SELECT * FROM appointment LIMIT 1",
    "a study that does not exist": """
        INSERT INTO subject BY NAME
        SELECT * REPLACE ('X' AS subject_id, 'GHOST-1' AS study_code) FROM subject LIMIT 1
    """,
    "a study that the site never signed": """
        INSERT INTO subject BY NAME
        SELECT * REPLACE ('X' AS subject_id, 'DUN' AS site_code, 'DUN-1' AS location_id)
        FROM subject WHERE study_code = 'BOREAL-102' LIMIT 1
    """,
    "work done before it was booked": """
        INSERT INTO appointment BY NAME
        SELECT * REPLACE (0 AS appointment_id, scheduled_on - 1 AS performed_on)
        FROM appointment WHERE performed_on IS NOT NULL LIMIT 1
    """,
    "a form typed in before the visit": """
        INSERT INTO appointment BY NAME
        SELECT * REPLACE (0 AS appointment_id, performed_on - 1 AS crf_entered_on)
        FROM appointment WHERE performed_on IS NOT NULL LIMIT 1
    """,
    "a status that nobody defined": """
        INSERT INTO appointment BY NAME
        SELECT * REPLACE (0 AS appointment_id, 'Done' AS status) FROM appointment LIMIT 1
    """,
    "a negative price": """
        INSERT INTO activity_price BY NAME
        SELECT * REPLACE (DATE '1999-01-01' AS valid_from, -1 AS price_usd)
        FROM activity_price LIMIT 1
    """,
    "a plan for the middle of a month": """
        INSERT INTO plan_activity BY NAME
        SELECT * REPLACE (month + 14 AS month) FROM plan_activity LIMIT 1
    """,
    "a subject without a sex": """
        INSERT INTO subject BY NAME
        SELECT * REPLACE ('X' AS subject_id, NULL AS sex) FROM subject LIMIT 1
    """,
}
# Names of truth.toml and of the reference files that would give the answers away.
SECRETS = ("pace", "dropout", "no_show", "share", "base_", "profile", "factor", "utilization")


@pytest.mark.parametrize("sql", BAD_ROWS.values(), ids=BAD_ROWS.keys())
def test_a_bad_row_is_refused(scratch: duckdb.DuckDBPyConnection, sql: str):
    with pytest.raises(duckdb.ConstraintException):
        scratch.execute(sql)


def test_every_table_is_loaded_after_the_ones_it_references(con: duckdb.DuckDBPyConnection):
    keys = foreign_keys(con)
    assert len(keys) > 20
    for key in keys:
        assert LOAD_ORDER.index(key.parent) <= LOAD_ORDER.index(key.table), key


def test_every_table_belongs_to_one_domain():
    tables = [table for group in DOMAINS.values() for table in group]
    assert sorted(tables) == sorted(LOAD_ORDER)


def test_everything_is_described(con: duckdb.DuckDBPyConnection):
    relations = read_catalog(con)
    assert [r.name for r in relations if not r.description] == []
    missing = [f"{r.name}.{c.name}" for r in relations for c in r.columns if not c.description]
    assert missing == []


def test_the_catalog_has_every_view(con: duckdb.DuckDBPyConnection):
    views = con.execute("SELECT view_name FROM duckdb_views() WHERE schema_name = 'mart'")
    assert {row[0] for row in views.fetchall()} == set(MARTS)


def test_a_reference_means_the_same_as_its_key(con: duckdb.DuckDBPyConnection):
    meaning = {(r.name, c.name): c.description for r in read_catalog(con) for c in r.columns}
    assert meaning["subject", "study_code"] == meaning["study", "study_code"]  # through cohort
    assert meaning["appointment", "status"] == meaning["appointment_status", "status"]
    assert meaning["activity", "cohort"] != meaning["cohort", "cohort"]  # it has its own comment


def test_the_truth_is_not_in_the_database(con: duckdb.DuckDBPyConnection):
    columns = {c.name for r in read_catalog(con) if not r.is_view for c in r.columns}
    assert [name for name in columns if any(secret in name for secret in SECRETS)] == []


def test_the_same_seed_builds_the_same_rows_everywhere(tables: dict[str, pd.DataFrame]):
    """The stored hashes are the same on every system and version that CI uses."""
    assert fingerprints(tables) == stored()


def test_another_seed_builds_another_network():
    one, other = (
        fingerprints(generate_tables(BuildConfig(scale=0.02, seed=seed))) for seed in (1, 2)
    )
    changed = {name for name in one if one[name] != other[name]}
    assert changed == {"subject", "appointment", "plan_activity", "headcount"}


def test_the_database_holds_the_generated_rows(
    con: duckdb.DuckDBPyConnection, tables: dict[str, pd.DataFrame]
):
    for name, frame in tables.items():
        assert scalar(con, f"SELECT count(*) FROM {name}") == len(frame), name


def test_building_again_replaces_the_file(tmp_path: Path):
    path, config = tmp_path / "new" / "planning.duckdb", BuildConfig(scale=0.02)
    first, second = build_database(path, config), build_database(path, config)
    assert first.rows == second.rows
    assert second.total_rows == sum(second.rows.values())
    with open_database(path) as con:
        assert scalar(con, "SELECT count(*) FROM appointment") == second.rows["appointment"]


def test_a_build_can_stay_in_memory():
    assert build_database(None, BuildConfig(scale=0.02)).path is None


def test_a_missing_database_says_how_to_build_it(tmp_path: Path):
    with pytest.raises(FileNotFoundError, match="planning-db build"):
        open_database(tmp_path / "nothing.duckdb")


@pytest.mark.parametrize("scale", [0, 0.001, 5.1])
def test_the_scale_has_limits(scale: float):
    with pytest.raises(ValueError, match="scale"):
        BuildConfig(scale=scale)
