"""Business days of every site, from public holidays plus its own closures.

Holidays are stored as data (``reference/holiday.csv``) instead of being computed at run time, so
the same version of this package always builds the same database. ``scripts/update_holidays.py``
refreshes the file.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from functools import cached_property

import numpy as np
import pandas as pd
from numpy.typing import ArrayLike, NDArray

from planning_db.config import HISTORY_START, HORIZON_END
from planning_db.months import day_number, days_to_months

CLOSED = "Closed"
OPEN_ON_HOLIDAY = "Open on holiday"


@dataclass(frozen=True)
class SiteCalendar:
    """Open days of one site between the start of the history and the end of the horizon."""

    site_code: str
    first_day: int
    is_open: NDArray[np.bool_]
    notes: dict[int, str]

    @property
    def days(self) -> NDArray[np.int64]:
        """Every day number covered by the calendar."""
        return np.arange(self.first_day, self.first_day + len(self.is_open))

    def snap(self, days: ArrayLike) -> NDArray[np.int64]:
        """The same day when the site is open, otherwise its next open day."""
        position = np.asarray(days, dtype=np.int64) - self.first_day
        position = np.clip(position, 0, len(self.is_open) - 1)
        return self._next_open[position] + self.first_day

    @cached_property
    def _next_open(self) -> NDArray[np.int64]:
        last = len(self.is_open) - 1
        position = np.where(self.is_open, np.arange(last + 1), last)
        return np.minimum.accumulate(position[::-1])[::-1]

    def open_days_by_month(self) -> dict[int, NDArray[np.int64]]:
        """Open day numbers of each month number."""
        days = self.days[self.is_open]
        months = days_to_months(days)
        breaks = np.flatnonzero(np.diff(months)) + 1
        return dict(zip(np.unique(months).tolist(), np.split(days, breaks), strict=True))


def build_calendars(
    sites: pd.DataFrame,
    holidays: pd.DataFrame,
    closures: pd.DataFrame,
    start: date = HISTORY_START,
    end: date = HORIZON_END,
) -> dict[str, SiteCalendar]:
    """One :class:`SiteCalendar` per site.

    Open days are Monday to Friday, minus public holidays, minus the site's own closures. A
    holiday listed as ``Open on holiday`` is worked.
    """
    first = day_number(start)
    days = np.arange(first, day_number(end) + 1)
    weekday = (days + 3) % 7  # 1970-01-01 was a Thursday
    calendars = {}
    for site in sites.itertuples(index=False):
        is_open = weekday < 5
        notes: dict[int, str] = {}
        for row in holidays[holidays["country_code"] == site.country_code].itertuples(index=False):
            position = day_number(row.holiday_date) - first
            if 0 <= position < len(days):
                is_open[position] = False
                notes[int(days[position])] = row.holiday_name
        for rule in closures[closures["site_code"] == site.site_code].itertuples(index=False):
            position = day_number(rule.closure_date) - first
            is_open[position] = rule.kind == OPEN_ON_HOLIDAY and weekday[position] < 5
            notes[int(days[position])] = rule.reason
        calendars[site.site_code] = SiteCalendar(site.site_code, first, is_open, notes)
    return calendars


def calendar_table(calendars: dict[str, SiteCalendar]) -> pd.DataFrame:
    """Long table: one row per site and day."""
    frames = []
    for calendar in calendars.values():
        days = calendar.days
        frames.append(
            pd.DataFrame(
                {
                    "site_code": calendar.site_code,
                    "calendar_date": days.astype("datetime64[D]"),
                    "is_business_day": calendar.is_open,
                    "note": [calendar.notes.get(day) for day in days.tolist()],
                }
            )
        )
    return pd.concat(frames, ignore_index=True)
