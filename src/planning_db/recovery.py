"""Does the SQL find what the simulation hid?

The generator follows rates and gaps that are never stored in the database (``truth.toml``). Here
they are put next to the values that the questions find. It is the best test of an analysis, and the
one that real data never allows: to compare the answer with the truth.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import duckdb

from planning_db.language import read_template, write
from planning_db.library import ask, find_question
from planning_db.reference import load_truth

YOUNGER, OLDER = "Adults 18-64", "Adults 65+"


@dataclass(frozen=True)
class Clue:
    """One thing that the simulation hid and the SQL had to find.

    Attributes:
        slug: Its name in ``templates/truth.toml``.
        source: The question that finds it.
        planted: The value that the generator used.
        found: The value in the answer.
        tolerance: Relative difference that chance alone can explain.
    """

    slug: str
    source: str
    planted: float | str
    found: float | str
    tolerance: float = 0.0

    @property
    def question(self) -> int:
        """Number of the question that finds it."""
        return find_question(self.source).number

    @property
    def is_found(self) -> bool:
        """Do both values agree?"""
        if isinstance(self.planted, str) or isinstance(self.found, str):
            return self.planted == self.found
        return abs(self.found / self.planted - 1) <= self.tolerance

    def describe(self, lang: str = "en") -> tuple[str, str, str]:
        """What was hidden, its planted value and the value found."""
        text = read_template("truth.toml")[self.slug]
        planted, found = (
            write(text["format"], {"value": value}, lang) for value in (self.planted, self.found)
        )
        return text[lang], planted, found


def _no_shows(con: duckdb.DuckDBPyConnection) -> list[Clue]:
    table, truth = ask(con, "no_shows"), load_truth().values

    def rate(rows) -> float:
        return rows["missed"].sum() / rows["booked"].sum()

    sites = {site: rate(rows) for site, rows in table.groupby("site_code")}
    middle = table["day_number"].between(2, 4)
    factors = truth["no_show_weekday"]["factors"]
    return [
        Clue(
            "no_show_site",
            "no_shows",
            truth["no_show"]["BRS"] / truth["no_show"]["ALB"],
            sites["BRS"] / sites["ALB"],
            0.10,
        ),
        Clue(
            "no_show_monday",
            "no_shows",
            factors[0] / (sum(factors[1:4]) / 3),
            rate(table[table["day_number"] == 1]) / rate(table[middle]),
            0.10,
        ),
    ]


def _subjects(con: duckdb.DuckDBPyConnection) -> list[Clue]:
    truth = load_truth()
    curve = ask(con, "retention")
    last = curve[curve["month_number"] == curve["month_number"].max()].set_index("cohort")
    months = curve["month_number"].max() + 1
    clues = [
        Clue(
            slug,
            "retention",
            100 * truth.dropout("ATLAS-301", cohort),
            -100 * math.log(last.loc[cohort, "still_in_study_pct"] / 100) / months,
            0.25,
        )
        for slug, cohort in (("dropout_younger", YOUNGER), ("dropout_older", OLDER))
    ]
    funnel = ask(con, "screening_funnel").set_index("study_code")
    planted = 100 * truth.study("LUMEN-118", "screen_failure")
    found = funnel.loc["LUMEN-118", "screen_failure_pct"]
    clues.append(Clue("screen_failure", "screening_funnel", planted, found, 0.15))
    # The first budget assumed the pace of the contract.
    paces = ask(con, "hockey_stick").set_index(["version_id", "pace"])["subjects_per_month"]
    planted = 100 * truth.pace("LUMEN-118", "ALB")
    found = 100 * paces["BUD-2025", "Real pace"] / paces["BUD-2025", "Planned pace"]
    clues.append(Clue("pace", "hockey_stick", planted, found, 0.10))
    return clues


def _forms(con: duckdb.DuckDBPyConnection) -> list[Clue]:
    planted = load_truth().values["crf_lag_days"]
    found = ask(con, "crf_backlog").set_index("site_code")["median_days"]
    return [Clue("slowest_forms", "crf_backlog", max(planted, key=planted.get), found.idxmax())]


def _money(con: duckdb.DuckDBPyConnection) -> list[Clue]:
    rules = load_truth().values["prices"]
    basket = ask(con, "margin_squeeze").set_index("year")
    growth = 100 * (basket.loc[2027] / basket.loc[2026] - 1)
    return [
        Clue(slug, "margin_squeeze", 100 * rules[rule], growth[column], 0.05)
        for slug, rule, column in (
            ("prices", "escalator", "revenue_usd"),
            ("supplies", "variable_cost_growth", "variable_cost_usd"),
            ("salaries", "wage_growth", "labor_usd"),
        )
    ]


def _gaps(con: duckdb.DuckDBPyConnection) -> list[Clue]:
    truth, table = load_truth().values, ask(con, "blind_spots")

    def names(pairs) -> str:
        return ", ".join(sorted({f"{study}: {activity}" for study, activity in pairs}))

    clues = []
    for slug, kind, gap in (
        ("unpriced", "missing_price", "No price"),
        ("untimed", "missing_time", "No time standard"),
    ):
        rows = table[table["gap"] == gap]
        planted = names((item["study"], item["activity"]) for item in truth[kind])
        found = names(zip(rows["study_code"], rows["activity_name"], strict=True))
        clues.append(Clue(slug, "blind_spots", planted, found))
    return clues


def recover(con: duckdb.DuckDBPyConnection) -> list[Clue]:
    """Everything that was hidden, with what the SQL found."""
    return [*_no_shows(con), *_subjects(con), *_forms(con), *_money(con), *_gaps(con)]
