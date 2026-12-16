"""The simulation: calendars, people, plans, prices and staff."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import numpy as np
import pandas as pd
import pytest
from conftest import SMALL

from planning_db.calendars import SiteCalendar, build_calendars
from planning_db.config import PLAN_VERSIONS, BuildConfig
from planning_db.finance import price_list, required_fte, role_costs
from planning_db.months import (
    day_number,
    days_to_months,
    month_index,
    month_label,
    month_start,
    months_to_dates,
)
from planning_db.planning import RULES, _spread, planned_enrollment
from planning_db.reference import load_reference, load_truth
from planning_db.rounding import steady_round
from planning_db.subjects import Unit, build_units, enrollment_curve, simulate_people

BUDGET_2026, BACKTEST_2026 = (
    next(v for v in PLAN_VERSIONS if v.version_id == name) for name in ("BUD-2026", "BT-2026")
)


@pytest.fixture(scope="module")
def reference() -> dict[str, pd.DataFrame]:
    return load_reference()


@pytest.fixture(scope="module")
def calendars(reference: dict[str, pd.DataFrame]) -> dict[str, SiteCalendar]:
    return build_calendars(reference["site"], reference["holiday"], reference["site_closure"])


@pytest.fixture(scope="module")
def units(
    reference: dict[str, pd.DataFrame], calendars: dict[str, SiteCalendar]
) -> dict[tuple[str, str], Unit]:
    return {(unit.study, unit.site): unit for unit in build_units(reference, calendars)}


# ------------------------------------------------------------------------------- months


def test_months_are_numbers_that_go_back_to_dates():
    december = month_index("2026-12")
    assert december == month_index(date(2026, 12, 15)) == month_index("2026-12-31")
    assert month_start(december + 1) == date(2027, 1, 1)
    assert month_label(december) == "2026-12"
    days = [day_number("2026-12-31"), day_number(date(2027, 1, 1))]
    assert days_to_months(days).tolist() == [december, december + 1]
    assert months_to_dates([december]).astype(str).tolist() == ["2026-12-01"]


# ---------------------------------------------------------------------------- calendars


def _is_open(calendar: SiteCalendar, day: str) -> bool:
    return bool(calendar.is_open[day_number(day) - calendar.first_day])


def test_weekends_holidays_and_closures_are_not_worked(calendars: dict[str, SiteCalendar]):
    assert _is_open(calendars["ALB"], "2026-12-15")  # a Tuesday
    assert not _is_open(calendars["ALB"], "2026-12-19")  # a Saturday
    assert not _is_open(calendars["DUN"], "2021-04-02")  # Good Friday in Chile
    assert not _is_open(calendars["ALB"], "2027-04-30")  # closed for an audit
    assert _is_open(calendars["BRS"], "2027-04-30")  # only ALB closes
    assert _is_open(calendars["CMB"], "2027-06-29")  # a holiday that the site works


def test_a_closed_day_moves_to_the_next_open_one(calendars: dict[str, SiteCalendar]):
    friday, saturday, monday = (day_number(f"2026-12-{day}") for day in (18, 19, 21))
    assert calendars["ALB"].snap([friday, saturday, monday]).tolist() == [friday, monday, monday]
    last = calendars["ALB"].days[-1]
    assert calendars["ALB"].snap([last + 400]).tolist() == [last]  # never outside the calendar


def test_open_days_by_month(calendars: dict[str, SiteCalendar]):
    december = calendars["BRS"].open_days_by_month()[month_index("2026-12")]
    assert len(december) == 22  # 23 weekdays and Christmas
    assert (days_to_months(december) == month_index("2026-12")).all()


# ------------------------------------------------------------------------------- people


def test_a_study_is_simulated_alone(
    units: dict[tuple[str, str], Unit], tables: dict[str, pd.DataFrame]
):
    """Adding or removing a study never changes the others."""
    people = simulate_people(units["BOREAL-102", "ALB"], SMALL, load_truth())
    stored = tables["subject"].query("study_code == 'BOREAL-102' and site_code == 'ALB'")
    columns = ["subject_id", "state", "cohort", "age_group", "location_id"]
    alone, together = (
        frame[columns].sort_values("subject_id").to_numpy().tolist() for frame in (people, stored)
    )
    assert alone == together


def test_enrollment_starts_slowly_and_fills_the_contract():
    curve = enrollment_curve(month_index("2025-01"), month_index("2025-12"), [1.0] * 12)
    assert curve.sum() == pytest.approx(1)
    assert curve[0] < curve[1] < curve[2] < curve[3]
    assert curve[3:].min() == pytest.approx(curve[3:].max())


def test_infants_carry_the_id_of_their_mother(tables: dict[str, pd.DataFrame]):
    people = tables["subject"]
    infants = people[people["mother_subject_id"].notna()]
    assert len(infants) > 50
    assert (infants["subject_id"] == infants["mother_subject_id"] + "-I").all()
    assert set(infants["cohort"]) == {"Infant"}
    assert set(infants["mother_subject_id"]) <= set(people["subject_id"])


def test_a_paused_study_sees_nobody_after_the_pause(tables: dict[str, pd.DataFrame]):
    activities = tables["activity"][["activity_id", "study_code", "activity_type"]]
    log = tables["appointment"].merge(activities, on="activity_id")
    log = log[log["study_code"] == "KESTREL-207"]
    after = log["performed_on"] >= pd.Timestamp("2025-07-15")
    assert (~after).sum() > 1000
    assert set(log.loc[after, "activity_type"]) == {"Data query"}  # the sponsor still asks


def test_the_future_is_only_in_the_agenda(tables: dict[str, pd.DataFrame]):
    log = tables["appointment"]
    ahead = log[log["scheduled_on"] > pd.Timestamp("2026-12-15")]
    assert set(ahead["status"]) == {"Scheduled", "Confirmed"}
    assert ahead[["performed_on", "crf_entered_on"]].isna().all(axis=None)
    assert log["performed_on"].max() < pd.Timestamp("2026-12-15")


def test_studies_that_have_not_started_have_no_history(tables: dict[str, pd.DataFrame]):
    status = tables["study"].set_index("study_code")["status"]
    active = set(status[tables["subject"]["study_code"].unique()])
    assert active == {"Backlog", "Finished", "Paused"}


# -------------------------------------------------------------------------------- plans


def test_work_between_two_months_is_shared():
    kernel = _spread(np.array([0.0, 45.65625]), np.array([1.0, 1.0]), 12)
    lead = 6
    assert kernel[lead] == pytest.approx(1)  # Day 0 stays in its month
    assert kernel[lead + 1] == pytest.approx(0.5)  # a month and a half later
    assert kernel[lead + 2] == pytest.approx(0.5)
    assert kernel.sum() == pytest.approx(2)


def _plan(unit: Unit, actual: np.ndarray, version, scenario: str = "Conservative") -> np.ndarray:
    """Enrollment of a plan when every month of the year is equally good."""
    season = [1.0] * 12
    return planned_enrollment(unit, actual, unit.first_month, version, scenario, SMALL, season)


@pytest.fixture(scope="module")
def late_study(units: dict[tuple[str, str], Unit]) -> tuple[Unit, np.ndarray, int]:
    """LUMEN-118 at ALB with exactly half of the pace that its contract needs."""
    unit = units["LUMEN-118", "ALB"]
    months = np.arange(unit.first_month, month_index("2031-12") + 1)
    pace = unit.contracted * SMALL.scale / (unit.last_month - unit.first_month + 1) / 2
    anchor = month_index(BUDGET_2026.published_on) - 1 - unit.first_month
    return unit, np.where(months <= unit.last_month, pace, 0.0), anchor


@pytest.mark.parametrize("version", [BUDGET_2026, BACKTEST_2026], ids=lambda v: v.method)
def test_a_plan_only_knows_what_had_happened(late_study, version):
    unit, actual, anchor = late_study
    surprise = actual.copy()
    surprise[anchor + 1 :] *= 3
    np.testing.assert_allclose(_plan(unit, actual, version), _plan(unit, surprise, version))


def test_the_contract_pace_catches_up_and_the_run_rate_does_not(late_study):
    unit, actual, anchor = late_study
    target = unit.contracted * SMALL.scale
    contract, run_rate = (_plan(unit, actual, v) for v in (BUDGET_2026, BACKTEST_2026))
    last = unit.last_month - unit.first_month
    assert contract[: last + 1].sum() == pytest.approx(target)
    assert contract[anchor + 1] > 2 * actual[0]  # the hockey stick
    assert run_rate[anchor + 1 : last + 1] == pytest.approx(actual[0])
    assert run_rate[: last + 1].sum() == pytest.approx(target / 2)
    assert run_rate.sum() == pytest.approx(target)  # the closing date moves instead


@pytest.mark.parametrize("scenario", RULES)
def test_no_plan_enrolls_more_than_the_contract(late_study, scenario: str):
    unit, actual, _ = late_study
    for version in (BUDGET_2026, BACKTEST_2026):
        assert _plan(unit, actual, version, scenario).sum() <= unit.contracted * SMALL.scale + 1e-9


def test_a_full_study_plans_nobody_else(late_study):
    unit, actual, anchor = late_study
    full = np.where(np.arange(len(actual)) <= anchor, actual, 0.0)
    full *= unit.contracted * SMALL.scale / full.sum()
    assert _plan(unit, full, BACKTEST_2026)[anchor + 1 :].sum() == 0


def test_which_plans_still_have_the_cancelled_and_the_paused_study(
    tables: dict[str, pd.DataFrame],
):
    plan = tables["plan_activity"].merge(tables["activity"][["activity_id", "study_code"]])
    cancelled = plan[plan["study_code"] == "GLACIER-150"]
    assert set(cancelled["scenario"]) == {"Optimistic"}
    assert set(cancelled["version_id"]) == {"BUD-2027"}
    paused = plan[plan["study_code"] == "KESTREL-207"]
    assert set(paused["version_id"]) == {"BUD-2025"}  # the only plan made before the pause


# ------------------------------------------------------------------------ money and staff


@pytest.mark.parametrize("tie", [0.665, 7.875, 37.575, 101.745])
def test_the_last_bit_does_not_decide_a_tie(tie: float):
    nearby = [np.nextafter(tie, 0), tie, np.nextafter(tie, 1000)]  # what other processors may give
    assert len({float(np.round(value, 2)) for value in nearby}) == 2
    assert len({float(steady_round(value, 2)) for value in nearby}) == 1


def test_prices_grow_every_year_and_supplies_grow_faster(reference: dict[str, pd.DataFrame]):
    prices = price_list(reference, load_truth())
    prices = prices[(prices["price_usd"] > 100) & (prices["site_code"] == "ALB")]
    prices = prices.assign(year=pd.to_datetime(prices["valid_from"]).dt.year)
    table = prices.pivot(index="activity_id", columns="year", values="price_usd")
    growth = (table[2030] / table[2029]).dropna()
    assert growth.to_numpy() == pytest.approx(1.03, abs=1e-4)
    costs = prices[prices["variable_cost_usd"] > 50]
    costs = costs.pivot(index="activity_id", columns="year", values="variable_cost_usd")
    assert (costs[2030] / costs[2029]).dropna().to_numpy() == pytest.approx(1.05, abs=3e-4)


def test_the_gaps_left_on_purpose_have_no_price_and_no_standard(tables: dict[str, pd.DataFrame]):
    names = tables["activity"].set_index(["study_code", "activity_name"])["activity_id"]
    prices, times = tables["activity_price"], tables["time_standard"]
    assert names["LUMEN-118 Substudy", "Substudy Visit B"] not in set(prices["activity_id"])
    unscheduled = prices[prices["activity_id"] == names["CORAL-205", "Unscheduled Visit"]]
    assert set(unscheduled["site_code"]) == {"ALB"}  # CMB has the same visit without a price
    assert names["HARBOR-330", "Extension Month 6"] not in set(times["activity_id"])


def test_salaries_depend_on_the_site_and_grow(reference: dict[str, pd.DataFrame]):
    costs = role_costs(reference, load_truth())
    nurse = costs[costs["role_id"] == "NURSE"]
    nurse = nurse.assign(year=pd.to_datetime(nurse["valid_from"]).dt.year)
    table = nurse.pivot(index="year", columns="site_code", values="monthly_cost_usd")
    assert (table["DUN"] > table["ALB"]).all()
    assert (table.loc[2027] / table.loc[2026]).to_numpy() == pytest.approx(1.06, abs=1e-3)


def test_two_ways_to_count_the_people_needed(
    con, tables: dict[str, pd.DataFrame], reference: dict[str, pd.DataFrame]
):
    """pandas sized the teams; the SQL view must need the same people."""
    ours = required_fte(
        tables["appointment"], tables["time_standard"], tables["calendar"], reference
    )
    ours["month"] = months_to_dates(ours["month"])
    theirs = con.execute(
        "SELECT site_code, role_id, month, fte_required::DOUBLE AS fte_sql "
        "FROM mart.capacity_month WHERE series = 'Actual'"
    ).df()
    ours = ours[ours["month"] <= pd.Timestamp("2026-11-01")].astype({"month": "datetime64[us]"})
    both = ours.merge(theirs.astype({"month": "datetime64[us]"}), how="left")
    assert len(both) > 1000
    np.testing.assert_allclose(both["fte"], both["fte_sql"], atol=1e-6)


def test_nobody_has_decided_the_staff_of_2027(tables: dict[str, pd.DataFrame]):
    staff = tables["headcount"]
    future = staff[staff["month"] >= pd.Timestamp("2026-12-01")]
    assert set(future["status"]) == {"Approved"}
    levels = future.groupby(["site_code", "role_id"])["fte"].nunique()
    assert (levels == 1).all()  # flat: no hire and no exit is planned
    new_site = staff[staff["site_code"] == "EVA"]
    assert new_site["month"].min() == pd.Timestamp("2027-01-01")


def test_the_staff_follows_the_size_of_the_network(tables: dict[str, pd.DataFrame]):
    smaller = BuildConfig(scale=SMALL.scale / 2)
    assert replace(smaller, scale=SMALL.scale) == SMALL
    minimum = load_truth().values["staffing"]["minimum_team"]["NURSE"] * SMALL.scale
    nurses = tables["headcount"].query("role_id == 'NURSE' and site_code != 'EVA'")
    assert nurses["fte"].min() >= minimum
