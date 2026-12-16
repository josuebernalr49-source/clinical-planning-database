"""Shared databases.

* ``con``: a small network (20% of the size), built once. For the rules and the files.
* ``full``: the published database. Only for what the data says, which needs its size.
* ``scratch``: a copy of the small one that a test can break. Every change is undone afterwards.
"""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from pathlib import Path

import duckdb
import matplotlib
import pandas as pd
import pytest

matplotlib.use("Agg")  # never open windows in tests (CI has no display)

from planning_db.config import BuildConfig
from planning_db.database import build_database, generate_tables, open_database

SMALL = BuildConfig(scale=0.2)
# Leaves a form pending. It names both columns because DuckDB 1.2 fails when an update names only
# one of the columns that a constraint compares.
NOT_TYPED = "performed_on = performed_on, crf_entered_on = NULL"


@pytest.fixture(scope="session")
def tables() -> dict[str, pd.DataFrame]:
    """The generated tables of the small network. Copy them before changing them."""
    return generate_tables(SMALL)


@pytest.fixture(scope="session")
def small_path(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("small") / "planning.duckdb"
    build_database(path, SMALL)
    return path


@pytest.fixture(scope="session")
def con(small_path: Path) -> Iterator[duckdb.DuckDBPyConnection]:
    with open_database(small_path) as connection:
        yield connection


@pytest.fixture(scope="session")
def full(tmp_path_factory: pytest.TempPathFactory) -> Iterator[duckdb.DuckDBPyConnection]:
    path = tmp_path_factory.mktemp("full") / "planning.duckdb"
    build_database(path)
    with open_database(path) as connection:
        yield connection


@pytest.fixture(scope="session")
def _breakable(
    small_path: Path, tmp_path_factory: pytest.TempPathFactory
) -> Iterator[duckdb.DuckDBPyConnection]:
    path = tmp_path_factory.mktemp("breakable") / "planning.duckdb"
    shutil.copy(small_path, path)
    with duckdb.connect(str(path)) as connection:
        yield connection


@pytest.fixture
def scratch(_breakable: duckdb.DuckDBPyConnection) -> Iterator[duckdb.DuckDBPyConnection]:
    _breakable.execute("BEGIN")
    yield _breakable
    _breakable.execute("ROLLBACK")
