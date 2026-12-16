"""The SQL library: business questions and data checks, with the metadata in their headers."""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import cache

import duckdb
import pandas as pd

from planning_db.database import sql_files

AREAS: dict[str, str] = {
    "Operations": "Operación",
    "Subjects": "Sujetos",
    "Money": "Dinero",
    "Staffing": "Personal",
    "Planning": "Planeación",
}
CHARTS: tuple[str, ...] = ("line", "stacked", "grouped", "hbar", "heatmap", "waterfall", "none")
_HEADER = re.compile(r"\A\s*/\*(?P<meta>.*?)\*/\s*(?P<sql>.*)\Z", re.DOTALL)


@dataclass(frozen=True)
class Chart:
    """How to draw an answer: the kind of chart and the column behind each channel."""

    kind: str
    channels: dict[str, str]


@dataclass(frozen=True)
class Question:
    """A business question and the query that answers it."""

    number: int
    slug: str
    area: str
    title: dict[str, str]
    why: dict[str, str]
    shows: str
    chart: Chart
    sql: str


@dataclass(frozen=True)
class Check:
    """A data test: a query that returns the rows that break a rule."""

    number: int
    slug: str
    title: dict[str, str]
    severity: str
    sql: str


@dataclass(frozen=True)
class CheckResult:
    """Outcome of a check, with a few of the offending rows."""

    check: Check
    failures: int
    examples: pd.DataFrame

    @property
    def status(self) -> str:
        """``ok``, ``warning`` or ``error``."""
        return "ok" if self.failures == 0 else self.check.severity


def parse_header(name: str, text: str) -> tuple[dict[str, str], str]:
    """Split a SQL file into its ``key: value`` header and its query.

    Raises:
        ValueError: if the file has no header or a header line has no key.
    """
    match = _HEADER.match(text)
    if match is None:
        raise ValueError(f"{name}: missing /* key: value */ header")
    meta = {}
    for line in match["meta"].strip().splitlines():
        key, separator, value = line.partition(":")
        if not separator:
            raise ValueError(f"{name}: header line without a key: {line!r}")
        meta[key.strip()] = value.strip()
    return meta, match["sql"].strip() + "\n"


def _parse_chart(name: str, text: str) -> Chart:
    kind, *channels = text.split()
    if kind not in CHARTS:
        raise ValueError(f"{name}: unknown chart {kind!r}")
    return Chart(kind, dict(item.split("=", 1) for item in channels))


def _split_name(name: str) -> tuple[int, str]:
    number, _, slug = name.removesuffix(".sql").partition("_")
    return int(number), slug


@cache
def load_questions() -> tuple[Question, ...]:
    """Every business question, in order."""
    questions = []
    for name, text in sql_files("questions"):
        meta, sql = parse_header(name, text)
        number, slug = _split_name(name)
        if meta["area"] not in AREAS:
            raise ValueError(f"{name}: unknown area {meta['area']!r}")
        questions.append(
            Question(
                number=number,
                slug=slug,
                area=meta["area"],
                title={"en": meta["title_en"], "es": meta["title_es"]},
                why={"en": meta["why_en"], "es": meta["why_es"]},
                shows=meta["shows"],
                chart=_parse_chart(name, meta["chart"]),
                sql=sql,
            )
        )
    return tuple(questions)


def find_question(key: str | int) -> Question:
    """A question by number (``13``) or by name (``budget_2027``)."""
    for question in load_questions():
        if str(key).lstrip("0") == str(question.number) or key == question.slug:
            return question
    raise KeyError(f"No question {key!r}. `planning-db questions` lists them")


def ask(con: duckdb.DuckDBPyConnection, key: str | int) -> pd.DataFrame:
    """Answer a question."""
    return con.execute(find_question(key).sql).df()


@cache
def load_checks() -> tuple[Check, ...]:
    """Every data check, in order."""
    checks = []
    for name, text in sql_files("checks"):
        meta, sql = parse_header(name, text)
        if meta["severity"] not in ("error", "warning"):
            raise ValueError(f"{name}: unknown severity {meta['severity']!r}")
        title = {"en": meta["title_en"], "es": meta["title_es"]}
        checks.append(Check(*_split_name(name), title, meta["severity"], sql))
    return tuple(checks)


def run_checks(con: duckdb.DuckDBPyConnection, examples: int = 5) -> list[CheckResult]:
    """Run every check and keep some of the rows that fail."""
    results = []
    for check in load_checks():
        rows = con.execute(check.sql).df()
        results.append(CheckResult(check, len(rows), rows.head(examples)))
    return results
