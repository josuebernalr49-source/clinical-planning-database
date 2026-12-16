"""What the data says, in words: one sentence per finding, in English and Spanish.

Every number comes from the answer to a question, so the README, the web explorer and the workbook
can never disagree with the database. The sentences are in ``templates/findings.toml``. Nothing here
knows the hidden truth of the simulation.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property
from typing import Any

import duckdb

from planning_db.database import scalar
from planning_db.language import LANGUAGES, read_template, write
from planning_db.library import ask, find_question


@dataclass(frozen=True)
class Finding:
    """One thing a manager should know.

    Attributes:
        slug: The question that proves it.
        values: The numbers behind the sentence.
    """

    slug: str
    values: dict[str, Any]

    @property
    def question(self) -> int:
        """Number of the question that proves it."""
        return find_question(self.slug).number

    @cached_property
    def headline(self) -> dict[str, str]:
        """The number to remember, by language."""
        return self._written("headline")

    @cached_property
    def text(self) -> dict[str, str]:
        """The sentence around it, by language."""
        return self._written("text")

    def _written(self, part: str) -> dict[str, str]:
        template = read_template("findings.toml")[self.slug]
        return {lang: write(template[lang][part], self.values, lang) for lang in LANGUAGES}


def _revenue_bridge(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    steps = ask(con, "revenue_bridge").set_index("step")["amount_usd"]
    studies = ask(con, "budget_achievement").set_index("study_code")["difference"]
    gap = steps["Actual"] - steps["Budget"]
    return {
        "cutoff": scalar(con, "SELECT cutoff_month FROM settings"),
        "rate": 100 * gap / steps["Budget"],
        "gap": -gap,
        "volume": 100 * steps["Volume"] / gap,
        "study": studies.idxmin(),
        "blame": 100 * studies.min() / studies[studies < 0].sum(),
    }


def _method_backtest(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    table = ask(con, "method_backtest")
    error = table[table["study_code"] == "All studies"].set_index("method")["wape_pct"]
    return {"old": error["Contract pace"], "new": error["Run rate"]}


def _budget_2027(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    table = ask(con, "budget_2027")
    total = table.groupby("scenario")["revenue_usd"].sum()
    base = table[table["scenario"] == "Conservative"].set_index("study_status")
    before = scalar(
        con,
        "SELECT sum(revenue_usd) FROM mart.pnl_month "
        "WHERE series = 'Actual' AND year(month) = 2025",
    )
    return {
        "low": total["Pessimistic"],
        "middle": total["Conservative"],
        "high": total["Optimistic"],
        "drop": 100 * (1 - total["Conservative"] / before),
        "pipeline": base.loc["Pipeline", "revenue_share_pct"],
    }


def _scenario_drivers(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    top = ask(con, "scenario_drivers").iloc[0]
    return {
        "study": top["study_code"],
        "status": top["study_status"],
        "share": top["swing_share_pct"],
    }


def _order_book(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    years = ask(con, "order_book").drop_duplicates("year").set_index("year")
    change, missing = years["vs_2026_pct"], years["to_sell_usd"]
    return {
        "change": change[2028],
        "next_fall": -change[2028],
        "later_fall": -change[2029],
        "next_missing": missing[2028],
        "later_missing": missing[2029],
    }


def _enrollment_deadlines(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    table = ask(con, "enrollment_deadlines")
    worst = table.loc[table["months_late"].idxmax()]
    return {
        "late": (table["months_late"] > 0).sum(),
        "contracts": len(table),
        "worst": worst["study_site"],
        "months": worst["months_late"],
    }


def _margin_squeeze(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    table = ask(con, "margin_squeeze").set_index("year")
    growth = 100 * (table.loc[2027] / table.loc[2026] - 1)
    return {
        "first": table.loc[2024, "margin_pct"],
        "last": table.loc[2027, "margin_pct"],
        "prices": growth["revenue_usd"],
        "supplies": growth["variable_cost_usd"],
        "salaries": growth["labor_usd"],
    }


def _hiring_plan(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    gap = ask(con, "capacity_2027").groupby("site_code")["fte_gap"].mean()
    plan = ask(con, "hiring_plan")
    needed = plan["needed_fte"].sum()
    hired = plan.loc[plan["decision"] == "Hire", "needed_fte"].sum()
    return {
        "site": gap.idxmin(),
        "free": -gap.min(),
        "needed": needed,
        "hired": hired,
        "covered": needed - hired,
        "cost": plan["new_cost_2027_usd"].sum(),
    }


def _idle_capacity(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    table = ask(con, "idle_capacity")
    year = table[table["year"] == 2027].set_index("site_code")
    idle = year["idle_usd"]
    return {
        "idle": idle.sum(),
        "share": 100 * idle.sum() / year["payroll_usd"].sum(),
        "site": idle.idxmax(),
        "part": idle.max(),
    }


def _blind_spots(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    table = ask(con, "blind_spots")
    unpriced = table[table["gap"] == "No price"]
    untimed = table[table["gap"] == "No time standard"]
    return {
        "unpriced": unpriced["quantity"].sum(),
        "lost": unpriced["revenue_at_risk_usd"].sum(),
        "untimed": untimed["quantity"].sum(),
        "hours": untimed["hidden_hours"].sum(),
    }


def _cancelled_study(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    table = ask(con, "cancelled_study")
    row = table.loc[table["cancelled_usd"].idxmax()]
    return {
        "study": row["cancelled_studies"],
        "amount": row["cancelled_usd"],
        "overstated": row["overstated_pct"],
    }


def _no_shows(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    table = ask(con, "no_shows")
    sites = table.groupby("site_code")[["missed", "booked"]].sum()
    site = (sites["missed"] / sites["booked"]).idxmax()
    monday = table[(table["site_code"] == site) & (table["day_number"] == 1)]
    return {
        "site": site,
        "monday": monday["no_show_pct"].iloc[0],
        "average": 100 * table["missed"].sum() / table["booked"].sum(),
    }


def _crf_backlog(con: duckdb.DuckDBPyConnection) -> dict[str, Any]:
    table = ask(con, "crf_backlog").set_index("site_code")
    days = table["median_days"]
    return {
        "slow": days.idxmax(),
        "slow_days": days.max(),
        "fast": days.idxmin(),
        "fast_days": days.min(),
        "old": table["older_than_30_days"].sum(),
    }


# Most important first. The key is the question that proves the finding.
FINDINGS: dict[str, Callable[[duckdb.DuckDBPyConnection], dict[str, Any]]] = {
    "revenue_bridge": _revenue_bridge,
    "method_backtest": _method_backtest,
    "budget_2027": _budget_2027,
    "scenario_drivers": _scenario_drivers,
    "order_book": _order_book,
    "enrollment_deadlines": _enrollment_deadlines,
    "margin_squeeze": _margin_squeeze,
    "hiring_plan": _hiring_plan,
    "idle_capacity": _idle_capacity,
    "blind_spots": _blind_spots,
    "cancelled_study": _cancelled_study,
    "no_shows": _no_shows,
    "crf_backlog": _crf_backlog,
}


def find(con: duckdb.DuckDBPyConnection) -> list[Finding]:
    """Compute every finding, most important first."""
    return [Finding(slug, measure(con)) for slug, measure in FINDINGS.items()]
