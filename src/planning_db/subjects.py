"""Subjects: who was contacted, who enrolled, and how each one left.

Every study-site is simulated on its own random stream. The result is a table with one row per
person and the *anchor* days of their life in the study (calls, Day 0, last visit, drop-out).
:mod:`planning_db.appointments` then turns those lives into an appointment log.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from planning_db.calendars import SiteCalendar
from planning_db.config import BuildConfig
from planning_db.months import DAYS_PER_MONTH, day_number, month_index
from planning_db.reference import Truth

FAR = 10**6  # a day number later than any date of the simulation

ENROLLED, COMPLETED, WITHDRAWN = "Enrolled", "Completed", "Withdrawn"
SCREENED, SCREEN_FAILURE, PRE_SCREENED = "Screened", "Screen failure", "Pre-screened"

MATERNAL, INFANT = "Maternal", "Infant"
MAIN, EXTENSION = "Main", "Extension"
PAIR = "Mother-infant pair"

AGE_GROUPS: dict[str, tuple[tuple[str, ...], tuple[float, ...]]] = {
    "Adults 18-64": (("18-39", "40-64"), (0.55, 0.45)),
    "Adults 65+": (("65-74", "75+"), (0.7, 0.3)),
    MATERNAL: (("18-39",), (1.0,)),
    INFANT: (("Under 1",), (1.0,)),
}
DEFAULT_AGES = (("18-39", "40-64", "65-74", "75+"), (0.42, 0.40, 0.13, 0.05))


@dataclass(frozen=True)
class Unit:
    """One study at one site: its contract, its protocol and its random stream."""

    study: str
    site: str
    contracted: int
    first_month: int
    last_month: int
    status: str
    is_pair: bool
    schedule: pd.DataFrame
    cohorts: pd.DataFrame
    locations: pd.DataFrame
    calendar: SiteCalendar

    def rng(self, config: BuildConfig) -> np.random.Generator:
        """Independent stream per study-site: adding a study never changes the others."""
        return np.random.default_rng(
            [config.seed, zlib.crc32(f"{self.study}/{self.site}".encode())]
        )

    def offset(self, milestone_or_name: str) -> tuple[int, int] | None:
        """Day offset and window of a milestone or activity (``None`` when it has no day)."""
        rows = self.schedule[
            (self.schedule["milestone"] == milestone_or_name)
            | (self.schedule["activity_name"] == milestone_or_name)
        ].dropna(subset=["day_offset"])
        if rows.empty:
            return None
        return int(rows["day_offset"].iloc[0]), int(rows["window_days"].iloc[0])


def enrollment_curve(first: int, last: int, season: list[float]) -> NDArray[np.float64]:
    """Share of the contract expected in each month: ramp-up, plateau and season.

    Args:
        first: First month number.
        last: Last month number (inclusive).
        season: Twelve relative factors, January first.
    """
    months = np.arange(first, last + 1)
    ramp = np.minimum(1.0, 0.35 + 0.25 * np.arange(len(months)))
    weights = ramp * np.asarray(season)[months % 12]
    return weights / weights.sum()


def _entry_days(
    unit: Unit, config: BuildConfig, truth: Truth, rng: np.random.Generator, ahead: int
) -> NDArray[np.int64]:
    """Day 0 (or birth) of every subject, up to ``ahead`` months after the extraction."""
    season = truth.values["season"]["factors"]
    curve = enrollment_curve(unit.first_month, unit.last_month, season)
    months = np.arange(unit.first_month, unit.last_month + 1)
    target = unit.contracted * config.scale
    expected = target * truth.pace(unit.study, unit.site) * curve
    expected *= np.exp(rng.normal(0, 0.07, len(expected)))
    counts = np.floor(expected + rng.random(len(expected))).astype(int)
    counts[np.cumsum(counts) > np.ceil(target)] = 0
    counts[months > config.cutoff_month + 1 + ahead] = 0

    open_days = unit.calendar.open_days_by_month()
    days = [
        rng.choice(open_days[month], size=count)
        for month, count in zip(months.tolist(), counts.tolist(), strict=True)
        if count
    ]
    return np.sort(np.concatenate(days)) if days else np.array([], dtype=np.int64)


def _before(
    unit: Unit, days: NDArray, low: int, high: int, rng: np.random.Generator
) -> NDArray[np.int64]:
    """An open day between ``low`` and ``high`` days before ``days`` (never after them)."""
    return np.minimum(unit.calendar.snap(days - rng.integers(low, high + 1, len(days))), days)


def _around(unit: Unit, days: NDArray, window: int, rng: np.random.Generator) -> NDArray[np.int64]:
    """An open day around ``days``; most of them inside the protocol window."""
    jitter = np.rint(rng.normal(0, 0.45 * window, len(days))).astype(np.int64)
    return unit.calendar.snap(days + np.clip(jitter, -window - 5, window + 5))


def _profile(people: pd.DataFrame, unit: Unit, rng: np.random.Generator) -> pd.DataFrame:
    """Location, sex and age group."""
    n = len(people)
    share = unit.locations["visit_share"].to_numpy(dtype=float)
    location = rng.choice(unit.locations["location_id"].to_numpy(), size=n, p=share / share.sum())
    sex = np.where(rng.random(n) < 0.53, "F", "M").astype(object)
    sex[(people["cohort"] == MATERNAL).to_numpy()] = "F"
    age = np.empty(n, dtype=object)
    for cohort in people["cohort"].unique():
        rows = (people["cohort"] == cohort).to_numpy()
        groups, weights = AGE_GROUPS.get(cohort, DEFAULT_AGES)
        age[rows] = rng.choice(groups, size=rows.sum(), p=weights)
    return people.assign(location_id=location, sex=sex, age_group=age)


def _not_enrolled(
    unit: Unit, entry: NDArray, config: BuildConfig, truth: Truth, rng: np.random.Generator
) -> pd.DataFrame:
    """People who were called or screened and did not enter the study."""
    screen_rate = truth.study(unit.study, "screen_failure")
    call_rate = truth.study(unit.study, "prescreen_failure")
    n_screen = int(np.rint(len(entry) * screen_rate / (1 - screen_rate)))
    n_call = int(np.rint((len(entry) + n_screen) * call_rate / (1 - call_rate)))
    base = rng.choice(entry, size=n_screen + n_call) if len(entry) else entry
    screening = _before(unit, base, 2, 14, rng)
    people = pd.DataFrame(
        {
            "registered": _before(unit, screening, 5, 20, rng),
            "screening": np.where(np.arange(len(base)) < n_screen, screening, FAR),
            "entry": FAR,
            "state": np.where(np.arange(len(base)) < n_screen, SCREEN_FAILURE, PRE_SCREENED),
        }
    )
    done = np.where(people["screening"] < FAR, people["screening"], people["registered"])
    return people[done < config.as_of_day]


def _lives(
    unit: Unit,
    entry: NDArray,
    cohort: NDArray,
    config: BuildConfig,
    truth: Truth,
    rng: np.random.Generator,
) -> pd.DataFrame:
    """Last visit, drop-out and current state of the people who reach Day 0."""
    today, n = config.as_of_day, len(entry)
    paused_on = truth.study(unit.study, "paused_on")
    pause = day_number(paused_on) if paused_on else FAR
    horizon = min(today, pause)

    rate = np.array([truth.dropout(unit.study, c) for c in cohort], dtype=float)
    waits = rng.exponential(1.0, n) * DAYS_PER_MONTH / np.where(rate > 0, rate, 1e-9)
    drop = entry + np.minimum(waits, FAR / 2).astype(np.int64) + 1

    end = unit.offset("Last Activity")
    last_visit = entry.copy() if end is None else _around(unit, entry + end[0], end[1], rng)
    extension_start = np.full(n, FAR)
    final = last_visit.copy()
    share = truth.study(unit.study, "extension_share")
    if share:
        joins = rng.random(n) < share
        start_offset, start_window = unit.offset("Extension Day 1")
        end_offset, end_window = unit.offset("Extension End")
        start = np.maximum(
            _around(unit, entry + start_offset, start_window, rng),
            unit.calendar.snap(last_visit + 1),
        )
        extension_start = np.where(joins, start, FAR)
        final = np.where(joins, _around(unit, entry + end_offset, end_window, rng), last_visit)

    withdrawn = drop < np.minimum(final, horizon)
    completed = ~withdrawn & (final < horizon)
    unrecorded = completed & (rng.random(n) < truth.study(unit.study, "last_visit_not_recorded"))
    if end is None:
        unrecorded[:] = False
    state = np.where(withdrawn, WITHDRAWN, np.where(completed, COMPLETED, ENROLLED)).astype(object)
    if unit.status == "Finished":
        state[unrecorded] = ENROLLED  # finished study whose subjects were never closed
    stop = np.minimum(np.where(withdrawn, drop, FAR), pause)
    if share:
        started = extension_start < np.minimum(stop, today)
        cohort = np.where(started, EXTENSION, MAIN).astype(object)
    comes_back = rng.random(n) < truth.study(unit.study, "early_termination_visit")
    closing = unit.calendar.snap(drop + rng.integers(0, 6, n))
    return pd.DataFrame(
        {
            "entry": entry,
            "cohort": cohort,
            "state": state,
            "stop": stop,
            "last_visit": last_visit,
            "extension_start": extension_start,
            "final_visit": final,
            "is_last_recorded": ~unrecorded,
            "closing_visit": np.where(withdrawn & comes_back & (closing < horizon), closing, FAR),
        }
    )


def _standard_people(
    unit: Unit, config: BuildConfig, truth: Truth, rng: np.random.Generator
) -> pd.DataFrame:
    """Studies in which the person who is called is the subject."""
    entry = _entry_days(unit, config, truth, rng, ahead=1)
    paused_on = truth.study(unit.study, "paused_on")
    if paused_on:
        entry = entry[entry < day_number(paused_on)]
    cohorts = unit.cohorts["cohort"].to_numpy()
    shares = unit.cohorts["enrollment_share"].to_numpy(dtype=float)
    cohort = rng.choice(cohorts, size=len(entry), p=shares / shares.sum()).astype(object)
    people = _lives(unit, entry, cohort, config, truth, rng)
    has_screening = unit.offset("Screening") is not None
    screening = _before(unit, entry, 4, 12, rng) if has_screening else np.full(len(entry), FAR)
    people["screening"] = screening
    people["registered"] = _before(unit, np.where(has_screening, screening, entry), 4, 18, rng)

    today = config.as_of_day
    people = people[people["registered"] < today]
    waiting = people["entry"] >= today
    screened = waiting & (people["screening"] < today)
    people.loc[waiting, "state"] = np.where(screened[waiting], SCREENED, PRE_SCREENED)
    others = _not_enrolled(unit, entry[entry < today], config, truth, rng)
    others["cohort"] = rng.choice(cohorts, size=len(others), p=shares / shares.sum())
    return pd.concat([people, others], ignore_index=True)


def _pairs(unit: Unit, config: BuildConfig, truth: Truth, rng: np.random.Generator) -> pd.DataFrame:
    """Mother-infant studies: the mother enrolls during pregnancy, the infant at birth."""
    today = config.as_of_day
    birth = _entry_days(unit, config, truth, rng, ahead=4)
    alone = rng.random(len(birth)) < truth.study(unit.study, "mothers_without_infant")
    entry = _before(unit, birth, 60, 120, rng)
    screening = _before(unit, entry, 4, 12, rng)
    postpartum = _around(unit, birth + 42, 7, rng)
    leaves = np.where(
        alone, entry + ((birth - entry) * rng.random(len(birth))).astype(int) + 1, FAR
    )
    withdrawn = leaves < today
    mothers = pd.DataFrame(
        {
            "entry": entry,
            "cohort": MATERNAL,
            "state": np.where(
                withdrawn, WITHDRAWN, np.where(postpartum < today, COMPLETED, ENROLLED)
            ),
            "stop": leaves,
            "last_visit": np.where(alone, FAR, postpartum),
            "extension_start": FAR,
            "final_visit": np.where(alone, FAR, postpartum),
            "is_last_recorded": True,
            "closing_visit": FAR,
            "screening": screening,
            "registered": _before(unit, screening, 4, 18, rng),
            "birth": np.where(alone, FAR, birth),
        }
    )
    waiting = mothers["entry"] >= today
    screened = waiting & (mothers["screening"] < today)
    mothers.loc[waiting, "state"] = np.where(screened[waiting], SCREENED, PRE_SCREENED)
    mothers = mothers[mothers["registered"] < today].reset_index(drop=True)

    born = mothers.index[mothers["birth"] < today - 2]
    first_visit = unit.calendar.snap(
        mothers.loc[born, "birth"].to_numpy() + rng.integers(0, 3, len(born))
    )
    infants = _lives(unit, first_visit, np.full(len(born), INFANT), config, truth, rng)
    infants["registered"] = mothers.loc[born, "birth"].to_numpy()
    infants["screening"] = FAR
    infants["mother_row"] = born.to_numpy()
    infants = infants[infants["entry"] < today]

    others = _not_enrolled(unit, entry[entry < today], config, truth, rng)
    others["cohort"] = MATERNAL
    return pd.concat([mothers, others, infants], ignore_index=True)


def simulate_people(unit: Unit, config: BuildConfig, truth: Truth) -> pd.DataFrame:
    """One row per person of a study-site, with their ID and anchor days.

    Infants take their mother's ID plus ``-I``, which is how real pairs are often coded and why
    "count the distinct IDs" gives a wrong number of subjects.
    """
    rng = unit.rng(config)
    people = (_pairs if unit.is_pair else _standard_people)(unit, config, truth, rng)
    far_columns = ["screening", "entry", "stop", "last_visit", "extension_start", "final_visit"]
    for column in [*far_columns, "closing_visit", "birth"]:
        values = people[column] if column in people else pd.Series(FAR, index=people.index)
        people[column] = values.fillna(FAR).astype(np.int64)
    people["is_last_recorded"] = people["is_last_recorded"].eq(True)
    if "mother_row" not in people:
        people["mother_row"] = np.nan
    people = _profile(people, unit, rng)

    is_infant = people["mother_row"].notna()
    order = people.loc[~is_infant].sort_values(["registered", "entry"], kind="stable").index
    prefix = f"{unit.study[:3]}-{unit.site}-"
    numbers = pd.Series(np.arange(1, len(order) + 1), index=order)
    ids = prefix + numbers.map("{:05d}".format)
    people["subject_id"] = ids.reindex(people.index).astype(object)
    mothers = people.loc[is_infant, "mother_row"].astype(int)
    people["mother_subject_id"] = pd.Series(None, index=people.index, dtype=object)
    people.loc[is_infant, "mother_subject_id"] = ids.loc[mothers].to_numpy()
    people.loc[is_infant, "subject_id"] = (ids.loc[mothers] + "-I").to_numpy()
    return people


def build_units(
    reference: dict[str, pd.DataFrame], calendars: dict[str, SiteCalendar]
) -> list[Unit]:
    """Every contracted study-site, sub-studies excluded (they share the main study's subjects)."""
    studies = reference["study"].set_index("study_code")
    units = []
    for contract in reference["study_site"].itertuples(index=False):
        study = studies.loc[contract.study_code]
        if isinstance(study["parent_study"], str):
            continue
        activities = reference["activity"]
        cohorts = reference["cohort"]
        locations = reference["location"]
        units.append(
            Unit(
                study=contract.study_code,
                site=contract.site_code,
                contracted=int(contract.contracted_subjects),
                first_month=month_index(contract.activated_on),
                last_month=month_index(contract.enrollment_closes_on),
                status=study["status"],
                is_pair=study["enrollment_unit"] == PAIR,
                schedule=activities[activities["study_code"] == contract.study_code],
                cohorts=cohorts[cohorts["study_code"] == contract.study_code],
                locations=locations[locations["site_code"] == contract.site_code],
                calendar=calendars[contract.site_code],
            )
        )
    return units
