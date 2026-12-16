"""Fixed frame of the fictional network: dates, plan versions and build settings."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from planning_db.months import day_number, month_index

HISTORY_START = date(2021, 1, 1)
AS_OF = date(2026, 12, 15)
HORIZON_END = date(2031, 12, 31)
SCENARIOS: tuple[str, ...] = ("Pessimistic", "Conservative", "Optimistic")
BASE_SCENARIO = "Conservative"

CONTRACT_PACE = "Contract pace"
RUN_RATE = "Run rate"


@dataclass(frozen=True)
class PlanVersion:
    """One published plan: when it was made, what it covers and how enrollment was assumed."""

    version_id: str
    version_type: str
    published_on: str
    first_month: str
    last_month: str
    method: str
    price_growth: float
    is_current: bool
    description: str


PLAN_VERSIONS: tuple[PlanVersion, ...] = (
    PlanVersion(
        "BUD-2025",
        "Budget",
        "2024-11-20",
        "2025-01",
        "2025-12",
        CONTRACT_PACE,
        0.05,
        False,
        "Budget 2025. Assumes every study enrolls at its contracted pace",
    ),
    PlanVersion(
        "BUD-2026",
        "Budget",
        "2025-11-20",
        "2026-01",
        "2026-12",
        CONTRACT_PACE,
        0.05,
        False,
        "Budget 2026. Same method; assumes a 5% price increase",
    ),
    PlanVersion(
        "BT-2026",
        "Backtest",
        "2025-11-20",
        "2026-01",
        "2026-12",
        RUN_RATE,
        0.03,
        False,
        "Budget 2026 made again with the run-rate method and only the data of that day",
    ),
    PlanVersion(
        "RF-2026-03",
        "Reforecast",
        "2026-03-20",
        "2026-04",
        "2026-12",
        CONTRACT_PACE,
        0.03,
        False,
        "First reforecast of 2026. Missing subjects are pushed into the remaining months",
    ),
    PlanVersion(
        "RF-2026-06",
        "Reforecast",
        "2026-06-19",
        "2026-07",
        "2026-12",
        CONTRACT_PACE,
        0.03,
        False,
        "Second reforecast of 2026",
    ),
    PlanVersion(
        "RF-2026-09",
        "Reforecast",
        "2026-09-18",
        "2026-10",
        "2026-12",
        CONTRACT_PACE,
        0.03,
        False,
        "Third reforecast of 2026",
    ),
    PlanVersion(
        "BUD-2027",
        "Budget",
        "2026-12-10",
        "2026-12",
        "2031-12",
        RUN_RATE,
        0.03,
        True,
        "Budget 2027 and five-year plan. Open studies follow their real enrollment pace",
    ),
)


@dataclass(frozen=True)
class BuildConfig:
    """What to build.

    Attributes:
        scale: Size of the network. 1.0 is the full database (about one million appointments);
            staffing scales with it, so ratios and findings keep their meaning.
        seed: Seed of every random stream. Same seed and scale, same database.
    """

    scale: float = 1.0
    seed: int = 42
    as_of: date = field(default=AS_OF)

    def __post_init__(self) -> None:
        if not 0.01 <= self.scale <= 5:
            raise ValueError(f"scale must be between 0.01 and 5, got {self.scale}")

    @property
    def as_of_day(self) -> int:
        """Extraction date as a day number."""
        return day_number(self.as_of)

    @property
    def cutoff_month(self) -> int:
        """Last complete month: the month before the extraction date."""
        return month_index(self.as_of) - 1
