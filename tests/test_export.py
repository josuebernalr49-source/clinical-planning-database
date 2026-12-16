"""The data outside the database: Parquet, CSV, sibling projects and the web explorer."""

from __future__ import annotations

import json
import re
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from planning_db.database import LOAD_ORDER, scalar
from planning_db.explorer import STATIC_FILES, _answer, _plain, build_explorer
from planning_db.export import export_for, export_tables
from planning_db.library import load_checks, load_questions


def test_parquet_keeps_every_row_and_type(con: duckdb.DuckDBPyConnection, tmp_path: Path):
    paths = export_tables(con, tmp_path / "parquet")
    assert [path.stem for path in paths] == list(LOAD_ORDER)
    for path in paths:
        same = con.execute(
            f"SELECT count(*) FROM (FROM {path.stem} EXCEPT ALL FROM '{path.as_posix()}')"
        ).fetchall()
        assert same == [(0,)], path.name
    types = con.execute(
        f"DESCRIBE FROM '{(tmp_path / 'parquet').as_posix()}/activity_price.parquet'"
    )
    assert "DECIMAL(9,2)" in {row[1] for row in types.fetchall()}


def test_csv_can_be_a_sample(con: duckdb.DuckDBPyConnection, tmp_path: Path):
    paths = export_tables(con, tmp_path, "csv", rows=5)
    assert {len(pd.read_csv(path)) for path in paths} <= {1, 2, 3, 4, 5}
    assert pd.read_csv(tmp_path / "appointment.csv")["appointment_id"].tolist() == [1, 2, 3, 4, 5]


def test_an_unknown_target_is_refused(con: duckdb.DuckDBPyConnection, tmp_path: Path):
    with pytest.raises(ValueError, match="Unknown format"):
        export_tables(con, tmp_path, "xml")
    with pytest.raises(ValueError, match="Unknown project"):
        export_for(con, "another-project", tmp_path)


def test_the_input_of_the_enrollment_forecast(con: duckdb.DuckDBPyConnection, tmp_path: Path):
    names = {path.name for path in export_for(con, "enrollment-scenario-forecast", tmp_path)}
    assert names == {
        "activities.csv.gz",
        "activity_master.csv",
        "metadata.json",
        "participants.csv",
        "plan.csv.gz",
        "studies.csv",
    }
    metadata = json.loads((tmp_path / "metadata.json").read_text(encoding="utf-8"))
    assert metadata == {"extracted_on": "2026-12-15", "synthetic": True}
    activities = pd.read_csv(tmp_path / "activities.csv.gz")
    done = "SELECT count(*) FROM mart.executed_activity WHERE activity_type <> 'Data query'"
    assert len(activities) == scalar(con, done)


def test_the_input_of_the_capacity_planner(con: duckdb.DuckDBPyConnection, tmp_path: Path):
    names = {path.name for path in export_for(con, "workforce-capacity-planner", tmp_path)}
    assert names == {
        "actuals.csv",
        "headcount.csv",
        "master_activities.csv",
        "plan.csv",
        "studies.csv",
        "time_standards.csv",
    }
    plan = pd.read_csv(tmp_path / "plan.csv")
    assert len(plan) > 1000


# ------------------------------------------------------------------------- the web explorer


@pytest.fixture(scope="module")
def site(con: duckdb.DuckDBPyConnection, tmp_path_factory: pytest.TempPathFactory) -> Path:
    folder = tmp_path_factory.mktemp("site")
    build_explorer(con, folder)
    return folder


@pytest.fixture(scope="module")
def catalog(site: Path) -> dict:
    return json.loads((site / "catalog.json").read_text(encoding="utf-8"))


def test_the_explorer_is_complete(site: Path, catalog: dict):
    assert all((site / name).exists() for name in (*STATIC_FILES, ".nojekyll"))
    assert {path.stem for path in (site / "data").iterdir()} == set(catalog["load_order"])
    assert len(catalog["questions"]) == len(load_questions())
    assert len(catalog["checks"]) == len(load_checks())
    page = (site / "index.html").read_text(encoding="utf-8")
    local = re.findall(r'(?:src|href)="(?!https?:|#|data:)([^"]+)"', page)
    assert local
    assert [name for name in local if not (site / name).exists()] == []


def test_the_explorer_gives_the_same_answers_from_its_own_files(site: Path, catalog: dict):
    """What the browser does: load the Parquet files, create the views and run every query."""
    with duckdb.connect() as browser:
        for table in catalog["load_order"]:
            path = (site / "data" / f"{table}.parquet").as_posix()
            browser.execute(f"CREATE TABLE {table} AS SELECT * FROM '{path}'")
        browser.execute("CREATE SCHEMA mart")
        for script in catalog["marts"]:
            browser.execute(script)
        for question in catalog["questions"]:
            fresh = json.loads(json.dumps(_answer(browser, question["sql"])))
            assert fresh == question["answer"], question["number"]
        for check in catalog["checks"]:
            assert len(browser.execute(check["sql"]).fetchall()) == check["failures"]


def test_every_text_of_the_explorer_has_both_languages(catalog: dict):
    for item in (*catalog["questions"], *catalog["checks"]):
        assert set(item["title"]) == {"en", "es"}
    for finding in catalog["findings"]:
        assert set(finding["headline"]) == set(finding["text"]) == {"en", "es"}


def test_json_gets_plain_values():
    assert _plain(float("nan")) is None
    assert _plain(2.0) == 2
    assert _plain("ALB") == "ALB"
