"""The Excel budget: every formula, in every scenario and language, against the database."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import duckdb
import pytest
from excel import Excel
from openpyxl.cell import Cell
from openpyxl.worksheet.worksheet import Worksheet

from planning_db.config import SCENARIOS
from planning_db.language import LANGUAGES, read_template, short_months, translate
from planning_db.library import ask
from planning_db.workbook import write_workbook

SECTION_SIZE = 13  # points of a section title
LABELS, FIRST_VALUE = 2, 3  # columns B and C
STATEMENT = ("quantity", "revenue_usd", "variable_cost_usd", "labor_usd", "margin_usd")
Rows = dict[str, list[Any]]


@pytest.fixture(scope="module", params=LANGUAGES)
def lang(request: pytest.FixtureRequest) -> str:
    return request.param


@pytest.fixture(scope="module")
def path(
    con: duckdb.DuckDBPyConnection, lang: str, tmp_path_factory: pytest.TempPathFactory
) -> Path:
    return write_workbook(con, tmp_path_factory.mktemp("workbook") / "new" / "budget.xlsx", lang)


# ------------------------------------------------ what the database says, read with plain SQL


def _statement(con: duckdb.DuckDBPyConnection, scenario: str) -> list[list[float]]:
    """2025, the 2026 estimate, 2027, change and change %, for each line of the statement."""
    years = con.execute(
        f"""
        SELECT {", ".join(f"sum({name})::DOUBLE" for name in STATEMENT)} FROM mart.pnl_month
        WHERE (year(month) <= 2026 AND series = 'Actual')
           OR (year(month) IN (2026, 2027) AND series = ?)
        GROUP BY year(month) HAVING year(month) >= 2025 ORDER BY year(month)
        """,
        [scenario],
    ).fetchall()
    lines = [list(line) for line in zip(*years, strict=True)]
    revenue, margin = lines[1], lines[4]
    lines = [[*line, line[2] - line[1], line[2] / line[1] - 1] for line in lines]
    return [*lines, [m / r for m, r in zip(margin, revenue, strict=True)]]


def _breakdown(con: duckdb.DuckDBPyConnection, scenario: str, label: str) -> Rows:
    """2026 estimate, 2027, change, margin and margin %, by study, site or month."""
    rows = con.execute(
        f"""
        WITH marked AS (
            SELECT *,
                year(month) = 2026 AND series IN ('Actual', $scenario) AS is_before,
                year(month) = 2027 AND series = $scenario AS is_after
            FROM mart.pnl_month
        )
        SELECT {label},
            coalesce(sum(revenue_usd) FILTER (WHERE is_before), 0)::DOUBLE,
            coalesce(sum(revenue_usd) FILTER (WHERE is_after), 0)::DOUBLE,
            coalesce(sum(margin_usd) FILTER (WHERE is_after), 0)::DOUBLE
        FROM marked GROUP BY ALL
        """,
        {"scenario": scenario},
    ).fetchall()
    return {
        name: [before, after, after - before, margin, margin / after if after else 0]
        for name, before, after, margin in rows
    }


def _scenarios(con: duckdb.DuckDBPyConnection) -> Rows:
    """Revenue, backlog, pipeline, margin, margin % and people of the three scenarios."""
    rows = con.execute(
        """
        WITH money AS (
            SELECT series,
                sum(revenue_usd) AS revenue,
                coalesce(sum(revenue_usd) FILTER (WHERE study_status = 'Backlog'), 0) AS backlog,
                coalesce(sum(revenue_usd) FILTER (WHERE study_status = 'Pipeline'), 0) AS pipeline,
                sum(margin_usd) AS margin
            FROM mart.pnl_month WHERE year(month) = 2027 GROUP BY series
        ),
        people AS (
            SELECT series, sum(fte_required) / 12 AS people
            FROM mart.capacity_month WHERE year(month) = 2027 GROUP BY series
        )
        SELECT series, revenue::DOUBLE, backlog::DOUBLE, pipeline::DOUBLE, margin::DOUBLE,
            (margin / revenue)::DOUBLE, people::DOUBLE
        FROM money JOIN people USING (series)
        """
    ).fetchall()
    return {name: values for name, *values in rows}


def _gaps(con: duckdb.DuckDBPyConnection, scenario: str) -> Rows:
    """People missing in each month of 2027 and their average, by site and in total."""
    rows = con.execute(
        """
        SELECT coalesce(site_code, 'Total'), month(month), sum(fte_gap)::DOUBLE
        FROM mart.capacity_month WHERE series = ? AND year(month) = 2027
        GROUP BY GROUPING SETS ((site_code, month), (month))
        """,
        [scenario],
    ).fetchall()
    table: Rows = {}
    for site, month, gap in rows:
        table.setdefault(site, [0.0] * 12)[month - 1] = gap
    return {site: [*values, sum(values) / 12] for site, values in table.items()}


def _jobs(con: duckdb.DuckDBPyConnection, scenario: str) -> Rows:
    """People needed and available, gap and use of the team, by job and in total."""
    rows = con.execute(
        """
        SELECT coalesce(role_name, 'Total'),
            sum(fte_required)::DOUBLE / 12, coalesce(sum(fte_available), 0)::DOUBLE / 12
        FROM mart.capacity_month JOIN role USING (role_id)
        WHERE series = ? AND year(month) = 2027
        GROUP BY GROUPING SETS ((role_name), ())
        """,
        [scenario],
    ).fetchall()
    return {job: [need, team, need - team, need / team] for job, need, team in rows}


def _bridge(con: duckdb.DuckDBPyConnection) -> Rows:
    """Each step as a share of the budget. The amounts are not formulas."""
    steps = ask(con, "revenue_bridge").set_index("step")["amount_usd"]
    return {step: [None, amount / steps["Budget"]] for step, amount in steps.items()}


def expected(con: duckdb.DuckDBPyConnection, scenario: str, lang: str) -> dict[str, Rows]:
    """The value of every formula: section -> row -> cells from column C."""
    text = read_template("workbook.toml")[lang]
    total = {text["total"]: _breakdown(con, scenario, "'Total'")["Total"]}
    months = _breakdown(con, scenario, "month(month)")

    def translated(rows: Rows) -> Rows:
        return {translate(name, lang): values for name, values in rows.items()}

    return {
        text["scenario"]: {text["scenario"]: [translate(scenario, lang)]},
        text["result"]: dict(zip(text["lines"], _statement(con, scenario), strict=True)),
        text["scenarios"]: translated(_scenarios(con)),
        text["by_study"]: _breakdown(con, scenario, "study_code") | total,
        text["by_site"]: _breakdown(con, scenario, "site_code") | total,
        text["by_month"]: {n: months[i] for i, n in enumerate(short_months(lang), 1)} | total,
        text["heat"]: _gaps(con, scenario),
        text["by_job"]: translated(_jobs(con, scenario)),
        text["bridge"]: translated(_bridge(con)) | {text["bridge_check"]: [0]},
    }


# -------------------------------------------------------------------------------- the tests


def _where(sheet: Worksheet, cell: Cell) -> tuple[str, str]:
    """The title of the section of a cell and the label of its row."""
    row = cell.row
    while sheet.cell(row, LABELS).font.sz != SECTION_SIZE:
        row -= 1
    return sheet.cell(row, LABELS).value, sheet.cell(cell.row, LABELS).value


@pytest.mark.parametrize("scenario", SCENARIOS)
def test_every_formula_matches_the_database(
    con: duckdb.DuckDBPyConnection, path: Path, lang: str, scenario: str
):
    excel, answers = Excel(path, translate(scenario, lang)), expected(con, scenario, lang)
    formulas = list(excel.formulas())
    assert len(formulas) > 250
    for sheet, cell in formulas:
        section, row = _where(excel.book[sheet], cell)
        wanted = answers[section][row][cell.column - FIRST_VALUE]
        found = excel.value(sheet, cell.coordinate)
        assert found == pytest.approx(wanted, abs=1e-6), (sheet, cell.coordinate, cell.value)


def test_the_file_already_shows_the_budget(path: Path):
    """The stored results are right, for the programs that do not calculate formulas."""
    excel = Excel(path)
    for sheet, cell in excel.formulas():
        stored = excel.stored[sheet][cell.coordinate].value
        assert stored == pytest.approx(excel.value(sheet, cell.coordinate), abs=1e-6)


def test_the_decisions_are_the_hiring_plan(con: duckdb.DuckDBPyConnection, path: Path, lang: str):
    text = read_template("workbook.toml")[lang]
    sheet = Excel(path).book[text["sheets"][1]]
    labels = {sheet.cell(row, LABELS).value: row for row in range(1, sheet.max_row + 1)}
    first = labels[text["decisions"].format(scenario=translate("Conservative", lang))] + 2
    plan = ask(con, "hiring_plan")
    sites = [sheet.cell(first + i, LABELS).value for i in range(len(plan))]
    people = [sheet.cell(first + i, 8).value for i in range(len(plan))]
    assert sites == plan["site_code"].tolist()
    assert people == pytest.approx(plan["needed_fte"].tolist())


def test_the_same_database_writes_the_same_file(
    con: duckdb.DuckDBPyConnection, path: Path, lang: str, tmp_path: Path
):
    again = write_workbook(con, tmp_path / "again.xlsx", lang)
    assert again.read_bytes() == path.read_bytes()


def test_an_unknown_language_is_refused(con: duckdb.DuckDBPyConnection, tmp_path: Path):
    with pytest.raises(ValueError, match="Unknown language"):
        write_workbook(con, tmp_path / "budget.xlsx", "fr")
