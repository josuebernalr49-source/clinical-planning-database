"""Refresh ``reference/holiday.csv`` from the ``holidays`` package.

The calendar is stored as data on purpose: a new release of the package can add a holiday to a past
year, and that would move every simulated appointment. Run this script only when the calendar
should really change, and rebuild the documentation afterwards.

    pip install holidays
    python scripts/update_holidays.py
"""

from __future__ import annotations

from pathlib import Path

import holidays
import pandas as pd

from planning_db.config import HISTORY_START, HORIZON_END
from planning_db.reference import read_reference

TARGET = Path(__file__).parents[1] / "src" / "planning_db" / "reference" / "holiday.csv"


def public_holidays(country: str) -> dict:
    """Public holidays of a country, with English names when the package has them."""
    years = range(HISTORY_START.year, HORIZON_END.year + 1)
    try:
        return holidays.country_holidays(country, years=years, language="en_US")
    except (KeyError, LookupError, ValueError):
        return holidays.country_holidays(country, years=years)


def main() -> None:
    """Write one row per country and holiday."""
    rows = []
    for country in sorted(read_reference("site")["country_code"].unique()):
        for day, name in sorted(public_holidays(country).items()):
            rows.append((country, day.isoformat(), name))
    table = pd.DataFrame(rows, columns=["country_code", "holiday_date", "holiday_name"])
    table.to_csv(TARGET, index=False, encoding="utf-8", lineterminator="\n")
    print(f"{TARGET.name}: {len(table)} holidays, {table['country_code'].nunique()} countries")


if __name__ == "__main__":
    main()
