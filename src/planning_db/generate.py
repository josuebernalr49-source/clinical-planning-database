"""Simulate the operation: subjects and appointments of every study-site."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import numpy as np
import pandas as pd

from planning_db.appointments import simulate_appointments
from planning_db.calendars import SiteCalendar
from planning_db.config import BuildConfig
from planning_db.months import days_to_months, month_index
from planning_db.reference import Truth
from planning_db.subjects import FAR, build_units, simulate_people

log = logging.getLogger(__name__)

SUBJECT_COLUMNS = [
    "subject_id",
    "study_code",
    "site_code",
    "location_id",
    "cohort",
    "sex",
    "age_group",
    "state",
    "mother_subject_id",
    "registered_on",
]
APPOINTMENT_COLUMNS = [
    "appointment_id",
    "subject_id",
    "activity_id",
    "location_id",
    "target_on",
    "scheduled_on",
    "performed_on",
    "crf_entered_on",
    "status",
]


@dataclass(frozen=True)
class Operation:
    """What happened in the network.

    Attributes:
        subjects: The ``subject`` table.
        appointments: The ``appointment`` table.
        enrollment: Subjects who reached Day 0, by study, site and month number. It is what the
            planners knew when they published each plan; it is not stored in the database.
    """

    subjects: pd.DataFrame
    appointments: pd.DataFrame
    enrollment: pd.DataFrame


def _as_dates(days: pd.Series) -> pd.Series:
    values = days.to_numpy(dtype=np.int64)
    dates = np.where(values < FAR, values, 0).astype("datetime64[D]").astype("datetime64[s]")
    return pd.Series(dates, index=days.index).where(values < FAR)


def simulate_operation(
    reference: dict[str, pd.DataFrame],
    calendars: dict[str, SiteCalendar],
    config: BuildConfig,
    truth: Truth,
) -> Operation:
    """Subjects, appointments and enrollment history of the whole network."""
    parents = reference["study"].dropna(subset=["parent_study"])
    activities = reference["activity"]
    people_frames, log_frames = [], []
    for unit in build_units(reference, calendars):
        if unit.first_month > month_index(config.as_of):
            continue  # pipeline and cancelled studies only exist in the plan
        people = simulate_people(unit, config, truth)
        children = parents.loc[parents["parent_study"] == unit.study, "study_code"]
        substudy = activities[activities["study_code"].isin(children)] if len(children) else None
        appointments = simulate_appointments(unit, people, config, truth, substudy)
        people_frames.append(people.assign(study_code=unit.study, site_code=unit.site))
        log_frames.append(appointments)
        log.info(
            "%s at %s: %s people, %s appointments",
            unit.study,
            unit.site,
            f"{len(people):,}",
            f"{len(appointments):,}",
        )

    subjects = pd.concat(people_frames, ignore_index=True)
    subjects["registered_on"] = _as_dates(subjects["registered"])
    subjects = subjects.sort_values(["study_code", "site_code", "subject_id"], ignore_index=True)

    table = pd.concat(log_frames, ignore_index=True)
    table = table.sort_values(
        ["booked", "subject_id", "activity_id", "performed"], kind="stable", ignore_index=True
    )
    table["appointment_id"] = np.arange(1, len(table) + 1)
    for name, source in (
        ("target_on", "target"),
        ("scheduled_on", "booked"),
        ("performed_on", "performed"),
        ("crf_entered_on", "crf_entered"),
    ):
        table[name] = _as_dates(table[source])
    return Operation(
        subjects[SUBJECT_COLUMNS], table[APPOINTMENT_COLUMNS], _history(subjects, config)
    )


def _history(subjects: pd.DataFrame, config: BuildConfig) -> pd.DataFrame:
    """Monthly enrollment; in mother-infant studies only the infants count."""
    paired = subjects.groupby("study_code")["mother_subject_id"].transform("count") > 0
    counted = ~paired | subjects["mother_subject_id"].notna()
    enrolled = subjects[counted & (subjects["entry"] < config.as_of_day)]
    return (
        enrolled.assign(month=days_to_months(enrolled["entry"]))
        .groupby(["study_code", "site_code", "month"])
        .size()
        .rename("entries")
        .reset_index()
    )
