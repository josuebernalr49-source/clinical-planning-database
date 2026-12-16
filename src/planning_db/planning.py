"""Published plans: budgets and reforecasts for three scenarios.

A plan is an expected value, not a simulation: planned enrollment by month is spread over each
protocol calendar with a drop-out assumption. Two enrollment methods coexist because the network
changed its mind:

* ``Contract pace`` (budgets and reforecasts up to September 2026) assumes every study will still
  reach its contract on time, so late subjects are pushed into the remaining months. The classic
  "hockey stick".
* ``Run rate`` (budget 2027) keeps the real pace of the last six months and moves the closing date.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from planning_db.config import (
    CONTRACT_PACE,
    HORIZON_END,
    PLAN_VERSIONS,
    SCENARIOS,
    BuildConfig,
    PlanVersion,
)
from planning_db.months import DAYS_PER_MONTH, month_index
from planning_db.reference import Truth
from planning_db.rounding import steady_round
from planning_db.subjects import EXTENSION, MATERNAL, Unit, enrollment_curve

LEAD = 6  # months before Day 0 covered by the kernels (calls, screening, pregnancy)
PREGNANCY_DAYS = 90
RUN_RATE_MONTHS = 6


@dataclass(frozen=True)
class ScenarioRules:
    """Assumptions behind a scenario."""

    pace: float
    dropout: float
    pipeline_share: float
    pipeline_delay: int


RULES: dict[str, ScenarioRules] = {
    "Pessimistic": ScenarioRules(pace=0.80, dropout=0.013, pipeline_share=0.80, pipeline_delay=3),
    "Conservative": ScenarioRules(pace=1.00, dropout=0.010, pipeline_share=0.95, pipeline_delay=0),
    "Optimistic": ScenarioRules(pace=1.25, dropout=0.008, pipeline_share=1.05, pipeline_delay=0),
}


def _spread(offsets: NDArray, weights: NDArray, length: int) -> NDArray[np.float64]:
    """Kernel of monthly lags for work that falls ``offsets`` days after Day 0.

    Day 0 is equally likely on any day of its month, so work at day 45 falls partly one month
    later and partly two months later.
    """
    lag = np.asarray(offsets, dtype=float) / DAYS_PER_MONTH + LEAD
    whole = np.floor(lag).astype(int)
    part = lag - whole
    kernel = np.zeros(length)
    for position, share in ((whole, 1 - part), (whole + 1, part)):
        inside = (position >= 0) & (position < length)
        np.add.at(kernel, position[inside], (weights * share)[inside])
    return kernel


def activity_kernels(
    unit: Unit, substudy: pd.DataFrame | None, dropout: float, truth: Truth, length: int
) -> dict[int, NDArray[np.float64]]:
    """Expected quantity of each activity, per enrolled subject, by months since Day 0.

    Data queries have no kernel: nobody plans them, although they take real hours.
    """
    screen_rate = truth.study(unit.study, "screen_failure")
    call_rate = truth.study(unit.study, "prescreen_failure")
    end = unit.offset(EXTENSION + " End") or unit.offset("Last Activity") or (0, 0)
    duration = max(end[0] / DAYS_PER_MONTH, 0.0)
    share_extension = truth.study(unit.study, "extension_share") or 0.0
    main_end = unit.offset("Last Activity")
    main_months = main_end[0] / DAYS_PER_MONTH if main_end else 0.0

    def survival(days: NDArray) -> NDArray[np.float64]:
        return np.exp(-dropout * np.maximum(days, 0) / DAYS_PER_MONTH)

    def active_share(month: NDArray) -> NDArray[np.float64]:
        stays = np.where(month < main_months, 1.0, share_extension if share_extension else 0.0)
        return np.where(month < duration, stays * np.exp(-dropout * month), 0.0)

    kernels: dict[int, NDArray[np.float64]] = {}
    months = np.arange(0, int(np.ceil(duration)) + 1, dtype=float)
    lost = active_share(months) * (1 - np.exp(-dropout))
    rates = {
        "Adverse Event": "adverse_events_per_month",
        "Serious Adverse Event": "serious_events_per_month",
        "Unscheduled Visit": "unscheduled_per_month",
    }
    rows = unit.schedule if substudy is None else pd.concat([unit.schedule, substudy])
    for row in rows.itertuples(index=False):
        name = row.activity_name
        one = np.ones(1)
        if name == "Data Query":
            continue
        if name == "Pre-screening Call":
            lead = PREGNANCY_DAYS if unit.is_pair else 0
            weight = one / ((1 - screen_rate) * (1 - call_rate))
            kernel = _spread(np.array([-18.0 - lead]), weight, length)
        elif name == "Screening":
            lead = PREGNANCY_DAYS if unit.is_pair else 0
            kernel = _spread(np.array([-8.0 - lead]), one / (1 - screen_rate), length)
        elif name == "Early Termination Visit":
            share = truth.study(unit.study, "early_termination_visit")
            kernel = _spread((months + 0.5) * DAYS_PER_MONTH, lost * share, length)
        elif name in rates:
            rate = truth.study(unit.study, rates[name])
            kernel = _spread(months * DAYS_PER_MONTH, active_share(months) * rate, length)
        else:
            step = 0 if np.isnan(row.repeat_every_days) else row.repeat_every_days
            start = {"Maternal Delivery Contact": 1, "Maternal Postpartum Visit": 42}.get(
                name, row.day_offset
            )
            days = start + step * np.arange(row.repeat_count, dtype=float)
            weights = survival(days)
            if row.cohort == EXTENSION:
                weights = weights * share_extension
            if row.cohort == MATERNAL:
                before_birth = name not in (
                    "Maternal Delivery Contact",
                    "Maternal Postpartum Visit",
                )
                days = days - (PREGNANCY_DAYS if before_birth else 0)
                weights = np.ones(len(days)) / (
                    1 - truth.study(unit.study, "mothers_without_infant")
                )
            if substudy is not None and row.activity_id in set(substudy["activity_id"]):
                weights = weights * truth.study(unit.study, "substudy_share")
            kernel = _spread(days, weights, length)
        kernels[int(row.activity_id)] = kernel
    return kernels


def planned_enrollment(
    unit: Unit,
    actual: NDArray[np.float64],
    origin: int,
    version: PlanVersion,
    scenario: str,
    config: BuildConfig,
    season: list[float],
) -> NDArray[np.float64]:
    """Enrollment by month: what had happened when the plan was published, plus the assumption.

    Args:
        unit: Study-site.
        actual: Real enrollment by month, starting at month number ``origin``.
        origin: Month number of the first position of ``actual`` and of the result.
        version: The plan being built.
        scenario: Scenario name.
        config: Build settings.
        season: Enrollment factor of each calendar month.
    """
    rules = RULES[scenario]
    months = origin + np.arange(len(actual))
    anchor = month_index(version.published_on) - 1
    known = np.where(months <= anchor, actual, 0.0)
    target = unit.contracted * config.scale
    factors = np.asarray(season)[months % 12]

    if unit.first_month > anchor:  # not started when the plan was published
        curve = enrollment_curve(unit.first_month, unit.last_month, season)
        planned = np.zeros(len(months))
        start = unit.first_month + rules.pipeline_delay - origin
        stop = min(start + len(curve), len(months))
        planned[start:stop] = curve[: stop - start] * target * rules.pipeline_share
        return planned

    remaining = max(target - known.sum(), 0.0)
    if unit.last_month <= anchor or remaining == 0:
        return known
    if version.method == CONTRACT_PACE:
        open_months = (months > anchor) & (months <= unit.last_month)
        weights = np.where(open_months, factors, 0.0)
        wanted = weights / weights.sum() * remaining * min(rules.pace, 1.15)
    else:
        recent = (months > anchor - RUN_RATE_MONTHS) & (months <= anchor)
        rate = known[recent].sum() / factors[recent].sum()
        wanted = np.where(months > anchor, factors * rate * rules.pace, 0.0)
    left = np.maximum(remaining - np.concatenate([[0.0], np.cumsum(wanted)[:-1]]), 0.0)
    return known + np.minimum(wanted, left)


def _is_planned(unit: Unit, version: PlanVersion, scenario: str, truth: Truth) -> bool:
    if unit.status == "Cancelled":
        # Cancelled in October 2026, but nobody removed it from the optimistic scenario.
        return version.is_current and scenario == "Optimistic"
    paused_on = truth.study(unit.study, "paused_on")
    return not (paused_on and month_index(paused_on) < month_index(version.published_on))


def build_plans(
    units: list[Unit],
    enrollment: pd.DataFrame,
    reference: dict[str, pd.DataFrame],
    config: BuildConfig,
    truth: Truth,
) -> pd.DataFrame:
    """The ``plan_activity`` table: every version, scenario, site, activity and month."""
    season = truth.values["season"]["factors"]
    studies = reference["study"].dropna(subset=["parent_study"])
    horizon = month_index(HORIZON_END)
    frames = []
    for unit in units:
        children = studies.loc[studies["parent_study"] == unit.study, "study_code"]
        activities = reference["activity"]
        substudy = activities[activities["study_code"].isin(children)] if len(children) else None
        origin = unit.first_month
        length = horizon - origin + 1
        mine = enrollment[
            (enrollment["study_code"] == unit.study) & (enrollment["site_code"] == unit.site)
        ]
        actual = np.zeros(length)
        actual[mine["month"].to_numpy() - origin] = mine["entries"].to_numpy()
        for scenario in SCENARIOS:
            kernels = activity_kernels(
                unit, substudy, RULES[scenario].dropout, truth, length + 2 * LEAD
            )
            for version in PLAN_VERSIONS:
                if not _is_planned(unit, version, scenario, truth):
                    continue
                entries = planned_enrollment(
                    unit, actual, origin, version, scenario, config, season
                )
                first, last = month_index(version.first_month), month_index(version.last_month)
                window = np.arange(first, last + 1)
                for activity_id, kernel in kernels.items():
                    full = np.convolve(entries, kernel)
                    position = window - origin + LEAD
                    inside = (position >= 0) & (position < len(full))
                    quantity = np.where(inside, full[np.clip(position, 0, len(full) - 1)], 0.0)
                    quantity = steady_round(quantity, 2)
                    keep = quantity > 0
                    if keep.any():
                        frames.append(
                            pd.DataFrame(
                                {
                                    "version_id": version.version_id,
                                    "scenario": scenario,
                                    "site_code": unit.site,
                                    "activity_id": activity_id,
                                    "month": window[keep],
                                    "quantity": quantity[keep],
                                }
                            )
                        )
    return pd.concat(frames, ignore_index=True)
