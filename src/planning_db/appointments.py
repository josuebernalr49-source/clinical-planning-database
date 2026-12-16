"""The appointment log: what was booked, what happened and when it was typed in.

Follows every person's protocol calendar day by day. Appointments can be missed, cancelled and
booked again; visits trigger data-entry delays and questions from the sponsor; and adverse events
and unscheduled visits arrive at random. Nothing is aggregated here: the log is the raw material
that the SQL layer has to make sense of.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from planning_db.config import BuildConfig
from planning_db.months import DAYS_PER_MONTH, days_to_months
from planning_db.reference import Truth
from planning_db.subjects import EXTENSION, FAR, INFANT, MATERNAL, Unit

CRF_ENTERED, CLOSED = "CRF entered", "Closed"
SCHEDULED, CONFIRMED, IN_CONSULTATION = "Scheduled", "Confirmed", "In consultation"
CANCELLED, NO_SHOW = "Cancelled", "No show"

CALL_LEAD_DAYS, VISIT_LEAD_DAYS = 14, 60
EXTENSION_START, EXTENSION_END = "Extension Day 1", "Extension End"
DELIVERY, POSTPARTUM = "Maternal Delivery Contact", "Maternal Postpartum Visit"
COLUMNS = ("person", "activity_id", "target", "booked", "performed", "status")


@dataclass
class UnitLog:
    """Builds the appointments of one study-site."""

    unit: Unit
    people: pd.DataFrame
    config: BuildConfig
    truth: Truth
    rng: np.random.Generator
    rows: list[tuple[NDArray, ...]] = field(default_factory=list)

    def __post_init__(self) -> None:
        activities = self.unit.schedule.set_index("activity_name")
        self.ids: dict[str, int] = activities["activity_id"].to_dict()
        self.types: dict[int, str] = dict(
            zip(activities["activity_id"], activities["activity_type"], strict=True)
        )
        self.today = self.config.as_of_day
        self.settings = self.truth.values["appointments"]

    # ------------------------------------------------------------------ writing rows

    def _add(self, person, activity, target, booked, performed, status) -> None:
        n = len(person)
        if n:
            values = (person, activity, target, booked, performed, status)
            self.rows.append(tuple(np.broadcast_to(v, n) for v in values))

    def _done(self, person, activity, target, day) -> None:
        self._add(person, activity, target, day, day, CRF_ENTERED)

    def _future(self, person, activity, target, booked, is_call) -> None:
        """Booked dates from today on: only those close enough to be in the agenda."""
        lead = np.where(is_call, CALL_LEAD_DAYS, VISIT_LEAD_DAYS)
        keep = booked <= self.today + lead
        person, booked = person[keep], booked[keep]
        activity = np.broadcast_to(activity, len(keep))[keep]
        target = np.broadcast_to(target, len(keep))[keep]
        near = booked <= self.today + 6
        draw = self.rng.random(len(person))
        status = np.where(near & (draw < 0.75) | (draw < 0.10), CONFIRMED, SCHEDULED)
        status = np.where((booked == self.today) & (draw < 0.12), IN_CONSULTATION, status)
        self._add(person, activity, target, booked, FAR, status)

    def _miss_rate(self, booked: NDArray, is_call: NDArray | bool) -> NDArray[np.float64]:
        weekday = np.asarray([*self.truth.values["no_show_weekday"]["factors"], 1.0, 1.0])
        rate = self.truth.values["no_show"][self.unit.site] * weekday[(booked + 3) % 7]
        rate = rate * np.where(np.isin(days_to_months(booked) % 12, (11, 0)), 1.25, 1.0)
        return rate * np.where(is_call, self.settings["call_no_show_factor"], 1.0)

    def _attempts(self, person, activity, target, booked, stop, is_call) -> None:
        """Give every booked date an outcome, and most missed ones a second date."""
        later = booked >= self.today
        self._future(person[later], activity[later], target[later], booked[later], is_call[later])
        keep = ~later
        person, activity, target = person[keep], activity[keep], target[keep]
        booked, stop, is_call = booked[keep], stop[keep], is_call[keep]
        draw = self.rng.random(len(person))
        miss = self._miss_rate(booked, is_call)
        missed = draw < miss
        cancelled = ~missed & (draw < miss + self.settings["cancelled"])
        done = ~(missed | cancelled)

        delay = self.rng.integers(1, 3, len(person))
        late = self.rng.random(len(person)) < self.settings["late_start"]
        shifted = self.unit.calendar.snap(booked + np.where(late, delay, 0))
        performed = np.where(shifted < np.minimum(stop, self.today), shifted, booked)
        self._add(
            person[done], activity[done], target[done], booked[done], performed[done], CRF_ENTERED
        )
        lost = ~done
        status = np.where(missed[lost], NO_SHOW, CANCELLED)
        self._add(person[lost], activity[lost], target[lost], booked[lost], FAR, status)

        rate = np.where(is_call, self.settings["rebooked_call"], self.settings["rebooked_visit"])
        again = lost & (self.rng.random(len(person)) < rate)
        wait = np.where(
            is_call,
            self.rng.integers(1, 4, len(person)),
            self.rng.integers(2, 13, len(person)),
        )
        second = self.unit.calendar.snap(booked + wait)
        again &= second < stop
        soon = again & (second >= self.today)
        self._future(person[soon], activity[soon], target[soon], second[soon], is_call[soon])
        past = again & ~soon
        self._done(person[past], activity[past], target[past], second[past])

    # ------------------------------------------------------------------ the protocol

    def _anchor(
        self,
        name: str,
        day: NDArray,
        target: NDArray | int,
        mask: NDArray,
        not_before: NDArray | None = None,
    ) -> None:
        """A visit whose day was decided with the person's life (Day 0, last visit...).

        With ``not_before`` some people miss a first date between that day and the visit.
        """
        person = np.flatnonzero(mask & (day < FAR))
        day = day[person]
        target = np.broadcast_to(target, len(self.people))[person]
        past = day < self.today
        activity = self.ids[name]
        self._done(person[past], activity, target[past], day[past])
        is_call = np.full((~past).sum(), self.types[activity] == "Phone contact")
        self._future(person[~past], activity, target[~past], day[~past], is_call)
        if not_before is not None:
            person, day, target = person[past], day[past], target[past]
            first = self.unit.calendar.snap(day - self.rng.integers(2, 11, len(person)))
            rate = self._miss_rate(first, False)
            missed = self.rng.random(len(person)) < rate / (1 - rate)
            missed &= (first < day) & (first > not_before[person])
            self._add(person[missed], activity, target[missed], first[missed], FAR, NO_SHOW)

    def _first_visit(self, name: str, mask: NDArray) -> None:
        """Day 0, sometimes after a first date that the person missed."""
        entry = self.people["entry"].to_numpy()
        screening = self.people["screening"].to_numpy()
        known = np.where(screening < FAR, screening, self.people["registered"].to_numpy())
        self._anchor(name, entry, entry, mask, not_before=known)

    def _calendar(self, rows: pd.DataFrame, mask: NDArray, limit: NDArray) -> None:
        """Every repeated call and visit between Day 0 and ``limit``."""
        rows = rows[rows["day_offset"] > 0]
        if rows.empty or not mask.any():
            return
        repeat = rows["repeat_count"].to_numpy(dtype=np.int64)
        step = rows["repeat_every_days"].fillna(0).to_numpy(dtype=np.int64)
        position = np.concatenate([np.arange(r) for r in repeat])
        index = np.repeat(np.arange(len(rows)), repeat)
        offset = rows["day_offset"].to_numpy(dtype=np.int64)[index] + position * step[index]
        window = rows["window_days"].to_numpy(dtype=np.int64)[index]
        activity = rows["activity_id"].to_numpy(dtype=np.int64)[index]
        is_call = (rows["activity_type"] == "Phone contact").to_numpy()[index]

        person = np.flatnonzero(mask & (self.people["entry"].to_numpy() < self.today))
        entry = self.people["entry"].to_numpy()[person][:, None]
        target = entry + offset[None, :]
        jitter = np.rint(self.rng.normal(0, 0.45 * window[None, :], target.shape)).astype(np.int64)
        edge = window[None, :] + 5 * (window[None, :] > 3)
        booked = self.unit.calendar.snap(target + np.clip(jitter, -edge, edge))
        keep = (booked < limit[person][:, None]) & (booked > entry)
        who, what = np.nonzero(keep)
        self._attempts(
            person[who],
            activity[what],
            target[keep],
            booked[keep],
            limit[person][who],
            is_call[what],
        )

    def _events(self, name: str, rate_key: str, mask: NDArray) -> None:
        """Adverse events and unscheduled visits: a random process while in the study."""
        rate = self.truth.study(self.unit.study, rate_key)
        if not rate or name not in self.ids:
            return
        people = self.people
        person = np.flatnonzero(mask & (people["entry"].to_numpy() < self.today))
        entry = people["entry"].to_numpy()[person]
        end = people[["stop", "final_visit"]].min(axis=1).to_numpy()[person]
        end = np.minimum(end, self.today)
        exposure = np.maximum(end - entry, 0)
        count = self.rng.poisson(rate * exposure / DAYS_PER_MONTH)
        person, entry, exposure, end = (np.repeat(v, count) for v in (person, entry, exposure, end))
        day = self.unit.calendar.snap(
            entry + 1 + (exposure * self.rng.random(len(person))).astype(np.int64)
        )
        keep = day < end
        self._done(person[keep], self.ids[name], FAR, day[keep])

    def build(self, substudy: pd.DataFrame | None = None) -> pd.DataFrame:
        """All the appointments of the unit."""
        people, unit = self.people, self.unit
        column = {name: people[name].to_numpy() for name in people.columns}
        infant = (column["cohort"] == INFANT) & people["mother_row"].notna().to_numpy()
        called = ~infant
        reached = called & (column["entry"] < FAR)
        schedule = unit.schedule
        screening_day = unit.offset("Screening")

        self._anchor("Pre-screening Call", column["registered"], FAR, called)
        if screening_day is not None:
            self._anchor("Screening", column["screening"], FAR, called, column["registered"])

        limit = np.minimum(column["stop"], column["last_visit"])
        if unit.is_pair:
            mother = reached & (column["cohort"] == MATERNAL)
            is_maternal = schedule["cohort"] == MATERNAL
            self._first_visit("Maternal Visit 1", mother)
            self._calendar(
                schedule[is_maternal], mother, np.minimum(column["stop"], column["birth"])
            )
            delivered = mother & (column["birth"] < self.today)
            contact = unit.calendar.snap(column["birth"].clip(max=self.today) + 1)
            self._anchor(DELIVERY, contact, column["birth"], delivered)
            self._anchor(
                POSTPARTUM, column["last_visit"], column["birth"] + 42, mother, column["birth"]
            )
            subject, rows = infant, schedule[schedule["cohort"] == INFANT]
        else:
            subject, rows = reached, schedule[schedule["cohort"].isna()]

        first = rows.loc[rows["day_offset"] == 0, "activity_name"].iloc[0]
        self._first_visit(first, subject)
        is_last = rows["milestone"] == "Last Activity"
        self._calendar(rows[~is_last], subject, limit)
        if is_last.any():
            last = rows[is_last].iloc[0]
            recorded = (
                subject & column["is_last_recorded"] & (column["last_visit"] < column["stop"])
            )
            recorded &= column["entry"] < self.today
            self._anchor(
                last["activity_name"],
                column["last_visit"],
                column["entry"] + int(last["day_offset"]),
                recorded,
                column["entry"],
            )
        if EXTENSION_START in self.ids:
            self._extension(schedule[schedule["cohort"] == EXTENSION], column, subject)
        if substudy is not None:
            share = self.truth.study(unit.study, "substudy_share")
            joins = subject & (self.rng.random(len(people)) < share)
            self.types |= dict(zip(substudy["activity_id"], substudy["activity_type"], strict=True))
            self._calendar(substudy, joins, limit)
        if "Early Termination Visit" in self.ids:
            self._anchor("Early Termination Visit", column["closing_visit"], FAR, subject)

        self._events("Adverse Event", "adverse_events_per_month", subject)
        self._events("Serious Adverse Event", "serious_events_per_month", subject)
        self._events("Unscheduled Visit", "unscheduled_per_month", subject)
        return self._typed_in(self._table())

    def _extension(self, rows: pd.DataFrame, column: dict, subject: NDArray) -> None:
        """Open-label extension: its own Day 1, calls, visit and end."""
        joined = subject & (column["extension_start"] < column["stop"])
        entry = column["entry"]
        offsets = rows.set_index("activity_name")["day_offset"].astype(int)
        self._anchor(
            EXTENSION_START,
            column["extension_start"],
            entry + offsets[EXTENSION_START],
            joined,
            column["last_visit"],
        )
        middle = rows[~rows["activity_name"].isin([EXTENSION_START, EXTENSION_END])]
        self._calendar(middle, joined, np.minimum(column["stop"], column["final_visit"]))
        finished = joined & column["is_last_recorded"] & (column["final_visit"] < column["stop"])
        self._anchor(
            EXTENSION_END,
            column["final_visit"],
            entry + offsets[EXTENSION_END],
            finished,
            column["extension_start"],
        )

    # ------------------------------------------------------------------ data entry

    def _table(self) -> pd.DataFrame:
        if not self.rows:
            return pd.DataFrame(columns=list(COLUMNS))
        stacked = [np.concatenate(parts) for parts in zip(*self.rows, strict=True)]
        return pd.DataFrame(dict(zip(COLUMNS, stacked, strict=True)))

    def _typed_in(self, log: pd.DataFrame) -> pd.DataFrame:
        """Add the day each form was entered and the sponsor's questions about it."""
        site, rng = self.unit.site, self.rng
        kind = log["activity_id"].map(self.types)
        done = (log["performed"] < FAR).to_numpy()
        mean = self.truth.values["crf_lag_days"][site]
        lag = rng.gamma(1.5, mean / 1.5, len(log)) * np.where(kind == "Phone contact", 0.5, 1.0)
        forgotten = rng.random(len(log)) < self.truth.values["crf_never_entered"][site]
        forgotten &= (kind != "Phone contact").to_numpy()
        entered = np.where(done & ~forgotten, log["performed"] + lag.astype(np.int64), FAR)
        entered = np.where(entered < self.today, entered, FAR)
        status = np.where(done & (entered == FAR), CLOSED, log["status"])
        log = log.assign(crf_entered=entered, status=status)

        if "Data Query" not in self.ids:
            return log
        visits = log[kind.isin(["Scheduled visit", "Unscheduled visit"]) & (entered < FAR)]
        count = rng.poisson(self.truth.values["queries_per_visit"][site], len(visits))
        person = np.repeat(visits["person"].to_numpy(), count)
        typed = np.repeat(visits["crf_entered"].to_numpy(), count)
        day = self.unit.calendar.snap(typed + rng.integers(3, 46, len(person)))
        keep = day < self.today
        queries = pd.DataFrame(
            {
                "person": person[keep],
                "activity_id": self.ids["Data Query"],
                "target": FAR,
                "booked": day[keep],
                "performed": day[keep],
                "status": CRF_ENTERED,
                "crf_entered": day[keep],
            }
        )
        return pd.concat([log, queries], ignore_index=True)


def simulate_appointments(
    unit: Unit,
    people: pd.DataFrame,
    config: BuildConfig,
    truth: Truth,
    substudy: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Appointment log of one study-site, with subject and location codes."""
    stream = unit.rng(config).spawn(1)[0]
    log = UnitLog(unit, people, config, truth, stream).build(substudy)
    rows = log["person"].to_numpy(dtype=np.int64)
    return log.assign(
        subject_id=people["subject_id"].to_numpy()[rows],
        location_id=people["location_id"].to_numpy()[rows],
    ).drop(columns="person")
