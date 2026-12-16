"""Prices, time standards, salaries and headcount."""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd

from planning_db.config import AS_OF, HORIZON_END, BuildConfig
from planning_db.months import days_to_months, month_index
from planning_db.reference import Truth
from planning_db.rounding import steady_round

ACTUAL, APPROVED = "Actual", "Approved"
LAST_APPROVED_MONTH = "2027-12"


def _site_activities(reference: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Every activity at every site where its study has a contract."""
    contracts = reference["study_site"].assign(
        first_year=lambda d: d["activated_on"].str[:4].astype(int)
    )
    studies = reference["study"][["study_code", "phase"]]
    return (
        contracts[["study_code", "site_code", "first_year"]]
        .merge(reference["activity"], on="study_code")
        .merge(studies, on="study_code")
        .sort_values(["activity_id", "site_code"], ignore_index=True)
    )


def price_list(reference: dict[str, pd.DataFrame], truth: Truth) -> pd.DataFrame:
    """Contract price and variable cost of each activity, by site and year.

    Prices grow with the contract escalator and variable costs grow faster. The prices left out
    on purpose in ``truth.toml`` are missing here too.
    """
    rules = truth.values["prices"]
    rows = []
    for item in _site_activities(reference).itertuples(index=False):
        if truth.is_missing("missing_price", item.study_code, item.activity_name, item.site_code):
            continue
        factor = rules["site_factor"][item.site_code]
        # Calls and screening happen in the year before Day 0 when a study opens in January.
        for year in range(item.first_year - 1, HORIZON_END.year + 1):
            age = max(year - item.first_year, 0)
            price = item.base_price_usd * factor * (1 + rules["escalator"]) ** age
            cost = item.base_variable_cost_usd * (1 + rules["variable_cost_growth"]) ** age
            rows.append(
                (
                    item.activity_id,
                    item.site_code,
                    date(year, 1, 1),
                    date(year, 12, 31),
                    float(steady_round(price, 2)),
                    float(steady_round(cost, 2)),
                )
            )
    columns = ["activity_id", "site_code", "valid_from", "valid_to"]
    return pd.DataFrame(rows, columns=[*columns, "price_usd", "variable_cost_usd"])


def time_standards(reference: dict[str, pd.DataFrame], truth: Truth) -> pd.DataFrame:
    """Minutes each role spends on one activity, by site."""
    rules = truth.values["time"]
    profiles = reference["time_profile"].set_index("profile")
    rows = []
    for item in _site_activities(reference).itertuples(index=False):
        if truth.is_missing("missing_time", item.study_code, item.activity_name, item.site_code):
            continue
        factor = rules["site_factor"][item.site_code] * rules["phase_factor"][item.phase]
        for role_id, minutes in profiles.loc[item.time_profile].items():
            if minutes > 0:
                value = max(round(minutes * factor), 1)
                rows.append((item.activity_id, item.site_code, role_id, value))
    return pd.DataFrame(rows, columns=["activity_id", "site_code", "role_id", "minutes"])


def role_costs(reference: dict[str, pd.DataFrame], truth: Truth) -> pd.DataFrame:
    """Monthly cost of one full-time person, by site, role and year."""
    rules = truth.values["prices"]
    rows = []
    first = int(reference["study_site"]["activated_on"].min()[:4])
    for site, factor in rules["wage_factor"].items():
        for role in reference["role"].itertuples(index=False):
            for year in range(first, HORIZON_END.year + 1):
                cost = role.base_monthly_cost_usd * factor
                cost *= (1 + rules["wage_growth"]) ** (year - first)
                cost = int(steady_round(cost, 0))
                rows.append((site, role.role_id, date(year, 1, 1), date(year, 12, 31), cost))
    columns = ["site_code", "role_id", "valid_from", "valid_to", "monthly_cost_usd"]
    return pd.DataFrame(rows, columns=columns)


def required_fte(
    appointments: pd.DataFrame,
    standards: pd.DataFrame,
    calendar: pd.DataFrame,
    reference: dict[str, pd.DataFrame],
) -> pd.DataFrame:
    """Full-time people needed for the executed work, by site, role and month number."""
    done = appointments.dropna(subset=["performed_on"])
    location_site = reference["location"].set_index("location_id")["site_code"]
    quantity = (
        pd.DataFrame(
            {
                "site_code": done["location_id"].map(location_site),
                "activity_id": done["activity_id"],
                "month": days_to_months(done["performed_on"].to_numpy()),
            }
        )
        .value_counts()
        .rename("quantity")
        .reset_index()
    )
    open_days = calendar[calendar["is_business_day"]]
    days = (
        pd.DataFrame(
            {
                "site_code": open_days["site_code"],
                "month": days_to_months(open_days["calendar_date"].to_numpy()),
            }
        )
        .value_counts()
        .rename("business_days")
        .reset_index()
    )
    hours_per_day = reference["site"][["site_code", "workday_hours"]]
    work = quantity.merge(standards, on=["activity_id", "site_code"])
    work["hours"] = work["quantity"] * work["minutes"] / 60
    total = work.groupby(["site_code", "role_id", "month"], as_index=False)["hours"].sum()
    total = total.merge(days, on=["site_code", "month"]).merge(hours_per_day, on="site_code")
    total["fte"] = total["hours"] / (total["business_days"] * total["workday_hours"])
    return total[["site_code", "role_id", "month", "fte"]]


def headcount(required: pd.DataFrame, config: BuildConfig, truth: Truth) -> pd.DataFrame:
    """People on the payroll, by site, role and month.

    The network reviews its teams every quarter, looking at the average need of the previous six
    months and aiming at a target utilization. Approved positions stay flat after the last real
    month: nobody has decided the 2027 hires yet, which is the question of the case study. The new
    site opens with a small approved team.
    """
    rules = truth.values["staffing"]
    step = rules["fte_step"] * config.scale
    minimum = rules["minimum_team"]
    cutoff, last = config.cutoff_month, month_index(LAST_APPROVED_MONTH)
    first = int(required["month"].min())
    rows = []
    for (site, role), need in required.groupby(["site_code", "role_id"], sort=True):
        series = need.set_index("month")["fte"].reindex(range(first, cutoff + 1)).fillna(0.0)
        smooth = series.rolling(6, min_periods=1).mean() / rules["target_utilization"]
        level = 0.0
        for month in range(first, cutoff + 1):
            if month == first or month % 3 == 0:
                level = float(np.ceil(smooth.loc[month] / step - 0.25) * step)
                if series.loc[:month].any():
                    level = max(level, minimum.get(role, 0.0) * config.scale)
            if level > 0:
                rows.append((site, role, month, round(level, 3), ACTUAL))
        if level > 0:
            rows += [
                (site, role, month, round(level, 3), APPROVED)
                for month in range(cutoff + 1, last + 1)
            ]
    opening = month_index(f"{AS_OF.year + 1}-01")
    for role, fte in rules["new_site_team"].items():
        rows += [
            ("EVA", role, month, round(fte * config.scale, 3), APPROVED)
            for month in range(opening, last + 1)
        ]
    return pd.DataFrame(rows, columns=["site_code", "role_id", "month", "fte", "status"])
