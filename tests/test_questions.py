"""Every question has an answer, a chart that fits it, and numbers that agree with the others."""

from __future__ import annotations

import re

import duckdb
import pandas as pd
import pytest

from planning_db.library import (
    AREAS,
    Question,
    _parse_chart,
    ask,
    find_question,
    load_questions,
)
from planning_db.tables import EMPTY, format_answer

QUESTIONS = load_questions()


@pytest.fixture(scope="module")
def answers(con: duckdb.DuckDBPyConnection) -> dict[str, pd.DataFrame]:
    return {question.slug: ask(con, question.slug) for question in QUESTIONS}


def test_the_questions_are_numbered_from_one():
    assert [q.number for q in QUESTIONS] == list(range(1, len(QUESTIONS) + 1))
    assert len({q.slug for q in QUESTIONS}) == len(QUESTIONS)
    assert {q.area for q in QUESTIONS} == set(AREAS)


@pytest.mark.parametrize("question", QUESTIONS, ids=lambda q: q.slug)
def test_a_question_is_complete(question: Question, answers: dict[str, pd.DataFrame]):
    answer = answers[question.slug]
    assert len(answer) > 0
    for text in (*question.title.values(), *question.why.values(), question.shows):
        assert text.strip()
    columns = set(question.chart.channels.values()) - {"diverging", "ordinal"}
    assert columns <= set(answer.columns)


@pytest.mark.parametrize("question", QUESTIONS, ids=lambda q: q.slug)
def test_an_answer_has_one_order_and_never_changes(
    con: duckdb.DuckDBPyConnection, question: Question, answers: dict[str, pd.DataFrame]
):
    _, order, last = question.sql.rpartition("ORDER BY")
    assert order, "an answer without an order can change"
    assert last.count("(") == last.count(")"), "the last clause must order the rows"
    pd.testing.assert_frame_equal(ask(con, question.slug), answers[question.slug])


@pytest.mark.parametrize("question", QUESTIONS, ids=lambda q: q.slug)
def test_a_reader_sees_the_same_numbers(question: Question, answers: dict[str, pd.DataFrame]):
    answer = answers[question.slug]
    shown = format_answer(answer)
    for name in answer.select_dtypes("number"):
        for value, text in zip(answer[name], shown[name], strict=True):
            if text != EMPTY:
                assert float(re.sub("[$,%]", "", text)) == pytest.approx(value, abs=0.06), name


def test_a_question_is_found_by_number_or_name():
    assert find_question("13") is find_question(13) is find_question("budget_2027")
    assert find_question("03").slug == "no_shows"
    with pytest.raises(KeyError, match="planning-db questions"):
        find_question("what is the meaning of life")


def test_an_unknown_chart_is_refused():
    with pytest.raises(ValueError, match="unknown chart"):
        _parse_chart("99_pie.sql", "pie x=a y=b")


# ------------------------------------------------------------------- numbers that must agree


def test_the_bridge_goes_from_the_budget_to_the_actual(answers: dict[str, pd.DataFrame]):
    steps = answers["revenue_bridge"].set_index("step")["amount_usd"]
    parts = steps[["Budget", "Volume", "Mix", "Price"]].sum()
    assert parts == pytest.approx(steps["Actual"], abs=2)  # each step is rounded


def test_the_bridge_and_the_statement_have_the_same_revenue(
    con: duckdb.DuckDBPyConnection, answers: dict[str, pd.DataFrame]
):
    revenue = con.execute(
        "SELECT sum(revenue_usd)::DOUBLE FROM mart.pnl_month "
        "WHERE series = 'Actual' AND year(month) = 2026"
    ).fetchall()[0][0]
    steps = answers["revenue_bridge"].set_index("step")["amount_usd"]
    assert steps["Actual"] == pytest.approx(revenue, abs=1)


def test_people_active_in_a_year_are_counted_once(
    con: duckdb.DuckDBPyConnection, answers: dict[str, pd.DataFrame]
):
    """Naive count: ask every subject whether they were there at some point of the year."""
    people = con.execute(
        "SELECT study_code, entry_month, exit_month FROM mart.subject_timeline "
        "JOIN settings AS cfg ON entry_month <= cfg.cutoff_month"
    ).df()
    answer = answers["active_in_year"].set_index(["year", "study_code"])["active_in_year"]
    for (year, study), count in answer.items():
        mine = people[people["study_code"] == study]
        there = mine["entry_month"].dt.year <= year
        # Whoever leaves in January was still there when the year started.
        there &= mine["exit_month"].isna() | (mine["exit_month"].dt.year >= year)
        assert there.sum() == count, (year, study)


def test_the_balance_question_closes(answers: dict[str, pd.DataFrame]):
    table = answers["active_subjects"]
    assert (table["opening"] + table["entries"] - table["exits"] == table["closing"]).all()


def test_the_budget_is_the_order_book_of_2027(answers: dict[str, pd.DataFrame]):
    budget = answers["budget_2027"]
    budget = budget[budget["scenario"] == "Conservative"]["revenue_usd"].sum()
    book = answers["order_book"]
    assert book[book["year"] == 2027]["revenue_usd"].sum() == pytest.approx(budget, abs=3)


@pytest.fixture(scope="module")
def monthly_gap(con: duckdb.DuckDBPyConnection) -> pd.Series:
    """People missing (or free, when negative) in the 2027 budget, by job, site and month."""
    table = con.execute(
        """
        SELECT r.role_name, c.site_code, c.month, c.fte_gap::DOUBLE AS fte_gap
        FROM mart.capacity_month AS c JOIN role AS r USING (role_id)
        WHERE c.series = 'Conservative' AND year(c.month) = 2027
        """
    ).df()
    return table.set_index(["role_name", "site_code", "month"])["fte_gap"].sort_index()


def test_every_hire_answers_a_gap(answers: dict[str, pd.DataFrame], monthly_gap: pd.Series):
    plan = answers["hiring_plan"]
    assert set(plan["decision"]) == {"Hire", "Cover from ALB"}
    for row in plan.itertuples(index=False):
        gap = monthly_gap.loc[row.role_name, row.site_code].loc[row.from_month : row.to_month]
        assert len(gap) == row.months_short >= 3
        assert gap.min() > 0
        assert gap.mean() == pytest.approx(row.average_gap_fte, abs=0.006)
        assert row.needed_fte >= row.average_gap_fte - 0.006


def test_free_people_are_not_promised_twice(
    answers: dict[str, pd.DataFrame], monthly_gap: pd.Series
):
    """What a site lends to the others, month by month, is less than what it has free."""
    plan = answers["hiring_plan"]
    covered = plan[plan["decision"] != "Hire"]
    months = covered.assign(
        site_code=covered["decision"].str.removeprefix("Cover from "),
        month=[
            pd.date_range(row.from_month, row.to_month, freq="MS").tolist()
            for row in covered.itertuples(index=False)
        ],
    ).explode("month")
    lent = months.groupby(["role_name", "site_code", "month"])["needed_fte"].sum()
    assert len(lent) > 0
    assert (lent <= -monthly_gap.reindex(lent.index)).all()
