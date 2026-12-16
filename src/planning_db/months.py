"""Month arithmetic on integers: ``year * 12 + month - 1``.

Integers make month windows, lags and convolutions plain array operations; they are turned
into dates (first day of the month) only when a table is written.
"""

from __future__ import annotations

from datetime import date

import numpy as np
from numpy.typing import ArrayLike, NDArray

DAYS_PER_MONTH = 30.4375
EPOCH_MONTH = 1970 * 12


def month_index(value: date | str) -> int:
    """Month number of a date or an ISO string (``"2026-11"`` or ``"2026-11-30"``)."""
    if isinstance(value, str):
        year, month = value.split("-")[:2]
        return int(year) * 12 + int(month) - 1
    return value.year * 12 + value.month - 1


def month_start(index: int) -> date:
    """First day of a month number."""
    return date(index // 12, index % 12 + 1, 1)


def month_label(index: int) -> str:
    """``"2026-11"`` for a month number."""
    return f"{index // 12:04d}-{index % 12 + 1:02d}"


def day_number(value: date | str) -> int:
    """Days since 1970-01-01."""
    return int(np.datetime64(value, "D").astype(int))


def days_to_months(days: ArrayLike) -> NDArray[np.int64]:
    """Month number of each day number."""
    months = np.asarray(days, dtype="datetime64[D]").astype("datetime64[M]")
    return months.astype(np.int64) + EPOCH_MONTH


def months_to_dates(months: ArrayLike) -> NDArray[np.datetime64]:
    """First day of each month number, as ``datetime64[D]``."""
    values = np.asarray(months, dtype=np.int64) - EPOCH_MONTH
    return values.astype("datetime64[M]").astype("datetime64[D]")
