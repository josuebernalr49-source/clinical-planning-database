"""Reference data: the hand-written CSV files and the hidden truth of the simulation."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from functools import cache
from importlib.resources import files
from typing import Any

import pandas as pd

TABLES: tuple[str, ...] = (
    "site",
    "location",
    "holiday",
    "site_closure",
    "sponsor",
    "study",
    "study_site",
    "cohort",
    "activity_type",
    "appointment_status",
    "subject_state",
    "scenario",
    "role",
    "time_profile",
    "activity",
)


@cache
def read_reference(name: str) -> pd.DataFrame:
    """One reference CSV (cached: copy it before changing it)."""
    resource = files("planning_db") / "reference" / f"{name}.csv"
    with resource.open(encoding="utf-8") as handle:
        return pd.read_csv(handle)


def load_reference() -> dict[str, pd.DataFrame]:
    """Every reference CSV as a data frame (fresh copies)."""
    return {name: read_reference(name).copy() for name in TABLES}


@dataclass(frozen=True)
class Truth:
    """Read-only access to ``truth.toml`` with per-study defaults."""

    values: dict[str, Any]

    def study(self, study: str, key: str) -> Any:
        """A study parameter, or its default."""
        studies = self.values["studies"]
        return studies.get(study, {}).get(key, studies["default"].get(key))

    def dropout(self, study: str, cohort: str) -> float:
        """Monthly drop-out rate of a cohort."""
        value = self.study(study, "dropout_per_month")
        if isinstance(value, dict):
            return float(value.get(cohort, self.values["studies"]["default"]["dropout_per_month"]))
        return float(value)

    def pace(self, study: str, site: str) -> float:
        """Real enrollment as a share of the contracted enrollment."""
        return float(self.values["pace"].get(f"{study}/{site}", 1.0))

    def is_missing(self, kind: str, study: str, activity: str, site: str) -> bool:
        """Was this price or time standard left out on purpose?"""
        return any(
            gap["study"] == study and gap["activity"] == activity and gap.get("site", site) == site
            for gap in self.values[kind]
        )


@cache
def load_truth() -> Truth:
    """The hidden truth of the simulation."""
    text = (files("planning_db") / "reference" / "truth.toml").read_text(encoding="utf-8")
    return Truth(tomllib.loads(text))
