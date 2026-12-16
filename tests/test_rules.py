"""The business rules of the views, on a network small enough to check with pencil and paper."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

import duckdb
import pytest

from planning_db.database import create_marts, create_schema
from planning_db.reference import load_reference

SHARED = ("activity_type", "appointment_status", "subject_state", "scenario")
# Two sites (BBB reports exits one month late) and one study for each situation.
NETWORK = """
INSERT INTO settings VALUES (DATE '2026-03-10', DATE '2026-02-01', DATE '2026-12-31', 1, 0, 'test');
INSERT INTO site VALUES
    ('AAA', 'Site A', 'XX', 'Country', DATE '2020-01-01', 'Active', 8, 0),
    ('BBB', 'Site B', 'XX', 'Country', DATE '2020-01-01', 'Active', 8, 1);
INSERT INTO location VALUES ('AAA-1', 'AAA', 'Main', 'Clinic'), ('BBB-1', 'BBB', 'Main', 'Clinic');
INSERT INTO calendar
    SELECT site_code, day::DATE, date_trunc('month', day)::DATE, isodow(day) <= 5, NULL
    FROM site, generate_series(DATE '2026-01-01', DATE '2026-12-31', INTERVAL 1 DAY) AS d (day);
INSERT INTO sponsor VALUES ('SPO', 'Sponsor', 'Company');
INSERT INTO study
    SELECT code, code, 'SPO', 'Design', 'Phase 3', 'Area', status, unit, parent
    FROM (VALUES
        ('MAIN', 'Backlog', 'Subject', NULL), ('ENDED', 'Finished', 'Subject', NULL),
        ('NO-MARK', 'Backlog', 'Subject', NULL), ('LONG', 'Backlog', 'Subject', NULL),
        ('PAIRS', 'Backlog', 'Mother-infant pair', NULL), ('GONE', 'Cancelled', 'Subject', NULL)
    ) AS t (code, status, unit, parent);
INSERT INTO study VALUES
    ('SUB', 'SUB', 'SPO', 'Design', 'Phase 3', 'Area', 'Backlog', 'Subject', 'MAIN');
INSERT INTO study_site
    SELECT study_code, site_code, 10, DATE '2026-01-01', DATE '2026-06-30' FROM study, site;
INSERT INTO cohort SELECT study_code, 'All' FROM study;
INSERT INTO activity
    SELECT id, study, name, type, milestone, NULL, NULL, NULL, NULL, 1
    FROM (VALUES
        (1, 'MAIN', 'Day 0', 'Scheduled visit', 'First Activity'),
        (2, 'MAIN', 'Month 1', 'Scheduled visit', 'Follow-up'),
        (3, 'MAIN', 'Month 2', 'Scheduled visit', 'Last Activity'),
        (4, 'MAIN', 'Closing Visit', 'Scheduled visit', 'Early Termination'),
        (5, 'MAIN', 'Adverse Event', 'Adverse event', 'Follow-up'),
        (6, 'MAIN', 'Data Query', 'Data query', 'Follow-up'),
        (7, 'SUB', 'Extra Sample', 'Scheduled visit', 'Follow-up'),
        (8, 'ENDED', 'Day 0', 'Scheduled visit', 'First Activity'),
        (9, 'ENDED', 'Visit', 'Scheduled visit', 'Follow-up'),
        (10, 'NO-MARK', 'Sample', 'Scheduled visit', 'Follow-up'),
        (11, 'LONG', 'Day 0', 'Scheduled visit', 'First Activity'),
        (12, 'LONG', 'Month 1', 'Scheduled visit', 'Last Activity'),
        (13, 'LONG', 'Extension Day 1', 'Scheduled visit', 'Follow-up'),
        (14, 'LONG', 'Extension End', 'Scheduled visit', 'Follow-up'),
        (15, 'PAIRS', 'Maternal Visit', 'Scheduled visit', 'Follow-up'),
        (16, 'PAIRS', 'Birth', 'Scheduled visit', 'First Activity'),
        (17, 'GONE', 'Day 0', 'Scheduled visit', 'First Activity')
    ) AS t (id, study, name, type, milestone);
INSERT INTO role VALUES
    ('NURSE', 'Nurse', 'Clinic', FALSE, 1), ('DATA', 'Typist', 'Office', TRUE, 2);
INSERT INTO plan_version VALUES
    ('OLD', 'Budget', DATE '2025-11-20', DATE '2026-01-01', DATE '2026-12-01', 'Contract pace',
     0.05, FALSE, 'A budget'),
    ('NOW', 'Budget', DATE '2026-03-05', DATE '2026-03-01', DATE '2026-12-01', 'Run rate',
     0.03, TRUE, 'The plan in force');
INSERT INTO plan_activity VALUES
    ('OLD', 'Conservative', 'AAA', 1, DATE '2026-01-01', 10),
    ('OLD', 'Conservative', 'AAA', 3, DATE '2026-03-01', 5),
    ('NOW', 'Conservative', 'AAA', 1, DATE '2026-04-01', 2.5),
    ('NOW', 'Conservative', 'AAA', 7, DATE '2026-04-01', 4),
    ('NOW', 'Conservative', 'AAA', 17, DATE '2026-04-01', 100);
-- Day 0 pays 100 and costs 20. It takes a nurse one hour and a typist half an hour.
INSERT INTO activity_price VALUES
    (1, 'AAA', DATE '2026-01-01', DATE '2026-12-31', 100, 20),
    (7, 'AAA', DATE '2026-01-01', DATE '2026-12-31', 50, 10);
INSERT INTO time_standard VALUES
    (1, 'AAA', 'NURSE', 60), (1, 'AAA', 'DATA', 30), (2, 'AAA', 'NURSE', 120);
-- 1680 a month are 10 an hour: 21 days of 8 hours.
INSERT INTO role_cost VALUES
    ('AAA', 'NURSE', DATE '2026-01-01', DATE '2026-12-31', 1680),
    ('AAA', 'DATA', DATE '2026-01-01', DATE '2026-12-31', 840);
INSERT INTO headcount VALUES ('AAA', 'NURSE', DATE '2026-01-01', 1.5, 'Actual');
"""


@dataclass(frozen=True)
class Life:
    """A person, what they did and what the timeline must say. ``visits`` is activity -> day."""

    subject: str
    study: str
    state: str
    visits: dict[int, str]
    entry: str | None = None
    exit: str | None = None
    rule: str | None = None
    exit_month: str | None = None
    site: str = "AAA"
    mother: str | None = None
    status: str = "CRF entered"


LIVES = [
    Life("active", "MAIN", "Enrolled", {1: "2026-01-05"}, "2026-01-05", None, "Still active"),
    Life(
        "last-visit", "MAIN", "Completed", {1: "2026-01-06", 2: "2026-02-03", 3: "2026-02-10"},
        "2026-01-06", "2026-02-10", "Exit activity", "2026-02-01",
    ),
    Life(
        "closing-visit", "MAIN", "Withdrawn", {1: "2026-01-06", 4: "2026-02-12", 5: "2026-02-25"},
        "2026-01-06", "2026-02-12", "Exit activity", "2026-02-01",
    ),
    Life(
        "left-in-silence", "MAIN", "Withdrawn", {1: "2026-01-07", 2: "2026-02-03", 5: "2026-02-20"},
        "2026-01-07", "2026-02-20", "Withdrawn: last record", "2026-02-01",
    ),
    Life(
        "query-after-leaving", "MAIN", "Withdrawn",
        {1: "2026-01-07", 2: "2026-01-30", 6: "2026-02-26"},
        "2026-01-07", "2026-01-30", "Withdrawn: last record", "2026-01-01",
    ),
    Life(
        "last-visit-lost", "MAIN", "Completed", {1: "2026-01-08", 2: "2026-02-04", 5: "2026-02-20"},
        "2026-01-08", "2026-02-04", "Completed: last activity", "2026-02-01",
    ),
    Life(
        "closed-before-day-0", "MAIN", "Withdrawn", {4: "2026-01-02", 1: "2026-01-09"},
        "2026-01-09", "2026-01-09", "Exit activity", "2026-01-01",
    ),
    Life(
        "in-the-substudy", "MAIN", "Enrolled", {1: "2026-01-12", 7: "2026-02-12"},
        "2026-01-12", None, "Still active",
    ),
    Life(
        "reported-late", "MAIN", "Completed", {1: "2026-01-05", 3: "2026-01-28"},
        "2026-01-05", "2026-01-28", "Exit activity", "2026-02-01", site="BBB",
    ),
    Life(
        "never-closed", "ENDED", "Enrolled", {8: "2026-01-05", 9: "2026-02-05"},
        "2026-01-05", "2026-02-05", "Finished study: last activity", "2026-02-01",
    ),
    Life(
        "no-marker", "NO-MARK", "Enrolled", {10: "2026-01-15"},
        "2026-01-15", None, "Still active",
    ),
    Life(
        "in-extension", "LONG", "Enrolled", {11: "2026-01-02", 12: "2026-01-30", 13: "2026-02-10"},
        "2026-01-02", None, "Still active",
    ),
    Life(
        "extension-over", "LONG", "Completed",
        {11: "2026-01-02", 12: "2026-01-30", 13: "2026-02-10", 14: "2026-02-25"},
        "2026-01-02", "2026-02-25", "Exit activity", "2026-02-01",
    ),
    Life(
        "without-extension", "LONG", "Completed", {11: "2026-01-02", 12: "2026-01-30"},
        "2026-01-02", "2026-01-30", "Exit activity", "2026-01-01",
    ),
    Life("mother", "PAIRS", "Enrolled", {15: "2026-01-05"}),
    Life(
        "mother-I", "PAIRS", "Enrolled", {16: "2026-02-05"},
        "2026-02-05", None, "Still active", mother="mother",
    ),
    Life("only-missed", "MAIN", "Enrolled", {1: "2026-01-05"}, status="No show"),
    Life("only-an-event", "MAIN", "Enrolled", {5: "2026-01-05"}),
    Life("not-admitted", "MAIN", "Screen failure", {2: "2026-01-05"}),
    Life("this-month", "MAIN", "Enrolled", {1: "2026-03-05"}, "2026-03-05", None, "Still active"),
]  # fmt: skip


@pytest.fixture(scope="module")
def tiny() -> Iterator[duckdb.DuckDBPyConnection]:
    with duckdb.connect() as con:
        create_schema(con)
        reference = load_reference()
        for name in SHARED:
            con.register("incoming", reference[name])
            con.execute(f"INSERT INTO {name} BY NAME SELECT * FROM incoming")
            con.unregister("incoming")
        con.execute(NETWORK)
        number = 0
        for life in LIVES:
            place = f"{life.site}-1"
            con.execute(
                "INSERT INTO subject VALUES (?, ?, ?, ?, 'All', 'F', '18-39', ?, ?, '2025-12-01')",
                [life.subject, life.study, life.site, place, life.state, life.mother],
            )
            for activity, day in life.visits.items():
                number += 1
                done = day if life.status == "CRF entered" else None
                con.execute(
                    "INSERT INTO appointment VALUES (?, ?, ?, ?, NULL, ?, ?, ?, ?)",
                    [number, life.subject, activity, place, day, done, done, life.status],
                )
        create_marts(con)
        yield con


@pytest.mark.parametrize("life", [x for x in LIVES if x.entry], ids=lambda life: life.subject)
def test_entry_and_exit(tiny: duckdb.DuckDBPyConnection, life: Life):
    rows = tiny.execute(
        "SELECT study_code, entry_on, exit_on, exit_rule, exit_month "
        "FROM mart.subject_timeline WHERE subject_id = ?",
        [life.subject],
    ).fetchall()
    days = [None if d is None else date.fromisoformat(d) for d in (life.entry, life.exit)]
    month = None if life.exit_month is None else date.fromisoformat(life.exit_month)
    assert rows == [(life.study, *days, life.rule, month)]


def test_who_is_not_a_subject(tiny: duckdb.DuckDBPyConnection):
    found = {row[0] for row in tiny.execute("FROM mart.subject_timeline").fetchall()}
    assert found.isdisjoint({"mother", "only-missed", "only-an-event", "not-admitted"})
    assert found == {life.subject for life in LIVES if life.entry}


def test_the_timeline_says_when_a_study_has_no_entry_marker(tiny: duckdb.DuckDBPyConnection):
    rules = dict(
        tiny.execute("SELECT subject_id, entry_rule FROM mart.subject_timeline").fetchall()
    )
    assert rules.pop("no-marker") == "First activity (no marker)"
    assert set(rules.values()) == {"First Activity marker"}


def test_the_balance_rolls_forward(tiny: duckdb.DuckDBPyConnection):
    rows = tiny.execute(
        """
        SELECT month, opening, entries, exits, closing FROM mart.subject_balance
        WHERE study_code = 'MAIN' AND site_code = 'AAA' ORDER BY month
        """
    ).fetchall()
    # Eight people enter in January and two leave. Four leave in February. March is not complete.
    assert rows == [(date(2026, 1, 1), 0, 8, 2, 6), (date(2026, 2, 1), 6, 0, 4, 2)]


def test_the_exit_of_a_late_site_counts_one_month_later(tiny: duckdb.DuckDBPyConnection):
    rows = tiny.execute(
        "SELECT exits, closing FROM mart.subject_balance WHERE site_code = 'BBB' ORDER BY month"
    ).fetchall()
    assert rows == [(0, 1), (1, 0)]


def test_revenue_cost_and_labor_of_the_executed_work(tiny: duckdb.DuckDBPyConnection):
    row = tiny.execute(
        """
        SELECT quantity, revenue_usd, variable_cost_usd, labor_usd, margin_usd
        FROM mart.pnl_month
        WHERE series = 'Actual' AND study_code = 'MAIN' AND site_code = 'AAA'
          AND month = DATE '2026-01-01'
        """
    ).fetchall()[0]
    # Eight Day 0, two Month 1, one closing visit and one adverse event. Only Day 0 has a price.
    # Day 0: one nurse hour (10) and half a typist hour (2.50). Month 1: two nurse hours (20).
    quantity, labor = 8 + 2 + 1 + 1, 8 * Decimal("12.50") + 2 * 20
    assert row == (quantity, 800, 160, labor, 800 - 160 - labor)


def test_work_without_a_price_or_a_standard_stays_empty(tiny: duckdb.DuckDBPyConnection):
    rows = tiny.execute(
        """
        SELECT DISTINCT activity_id, revenue_usd, hours FROM mart.activity_month
        WHERE series = 'Actual' AND activity_id IN (2, 5) AND month = DATE '2026-01-01'
        ORDER BY activity_id
        """
    ).fetchall()
    assert rows == [(2, None, 2 * 2), (5, None, None)]


def test_the_month_in_progress_is_not_an_actual(tiny: duckdb.DuckDBPyConnection):
    months = tiny.execute(
        "SELECT max(month) FROM mart.activity_month WHERE series = 'Actual'"
    ).fetchall()
    assert months == [(date(2026, 2, 1),)]


def test_the_plan_joins_the_substudy_and_leaves_out_the_cancelled_study(
    tiny: duckdb.DuckDBPyConnection,
):
    rows = tiny.execute(
        """
        SELECT study_code, sum(quantity), sum(revenue_usd) FROM mart.pnl_month
        WHERE series = 'Conservative' GROUP BY study_code
        """
    ).fetchall()
    assert rows == [("MAIN", Decimal("6.5"), Decimal(250 + 200))]


def test_people_needed_against_people_available(tiny: duckdb.DuckDBPyConnection):
    rows = tiny.execute(
        """
        SELECT role_id, hours, business_days, fte_required, fte_available, fte_gap
        FROM mart.capacity_month
        WHERE series = 'Actual' AND site_code = 'AAA' AND month = DATE '2026-01-01'
        ORDER BY role_id
        """
    ).fetchall()
    month = 22 * 8  # hours of one person in January
    typist, nurse = rows
    assert typist[:3] == ("DATA", 4, 22)
    assert float(typist[3]) == pytest.approx(4 / month)
    assert typist[4] is None
    assert typist[5] == typist[3]  # nobody available: all the work is a gap
    assert nurse[:3] == ("NURSE", 8 * 1 + 2 * 2, 22)
    assert float(nurse[5]) == pytest.approx(12 / month - 1.5)


def test_a_plan_is_compared_with_what_happened(tiny: duckdb.DuckDBPyConnection):
    rows = tiny.execute(
        """
        SELECT month, months_ahead, activity_id, planned_quantity, actual_quantity
        FROM mart.plan_vs_actual
        WHERE version_id = 'OLD' AND scenario = 'Conservative' AND site_code = 'AAA'
          AND activity_id IN (1, 3)
        ORDER BY month, activity_id
        """
    ).fetchall()
    # Work that nobody planned counts as an error too. March is not complete, so it is left out.
    assert rows == [(date(2026, 1, 1), 2, 1, 10, 8), (date(2026, 2, 1), 3, 3, 0, 1)]
