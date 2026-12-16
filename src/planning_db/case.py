"""The complete case: the 2027 budget workbook, the staffing plan and the decision memo."""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

from planning_db.config import BASE_SCENARIO, SCENARIOS
from planning_db.database import read_report, scalar
from planning_db.figures import save_figures
from planning_db.findings import find
from planning_db.language import (
    month_name,
    number,
    percent,
    template_text,
    translate,
    write,
)
from planning_db.library import ask
from planning_db.workbook import write_workbook

MEMO_FILES: dict[str, str] = {"en": "budget-2027.md", "es": "budget-2027.es.md"}
WORDS: dict[str, dict[str, str]] = {
    "en": {
        "Actual 2025": "2025 actual",
        "Estimate 2026": "2026 estimate",
        "quantity": "Activities",
        "revenue_usd": "Revenue",
        "variable_cost_usd": "Variable costs",
        "labor_usd": "Labor",
        "margin_usd": "Contribution margin",
        "margin_pct": "Margin",
        "people": "People needed (average)",
        "hiring": "Site | Job | From | People | Decision | New cost 2027",
    },
    "es": {
        "Actual 2025": "Real 2025",
        "Estimate 2026": "Estimado 2026",
        "quantity": "Actividades",
        "revenue_usd": "Ingreso",
        "variable_cost_usd": "Costos variables",
        "labor_usd": "Mano de obra",
        "margin_usd": "Margen de contribución",
        "margin_pct": "Margen",
        "people": "Personas necesarias (promedio)",
        "hiring": "Centro | Cargo | Desde | Personas | Decisión | Costo nuevo 2027",
    },
}


def budget_summary(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """2025, the 2026 estimate and the three 2027 scenarios, one column each."""
    table = read_report(con, "budget_summary").set_index("label")
    return table.loc[["Actual 2025", "Estimate 2026", *SCENARIOS]].T


def _summary_table(con: duckdb.DuckDBPyConnection, lang: str) -> str:
    table, words = budget_summary(con), WORDS[lang]
    names = [words.get(name) or f"2027 {translate(name, lang).lower()}" for name in table.columns]
    lines = ["| | " + " | ".join(names) + " |", "|---|" + "---:|" * len(names)]
    for row, values in table.iterrows():
        if row == "margin_pct":
            cells = [percent(value, lang) for value in values]
        elif row == "people":
            cells = [number(value, 1, lang) for value in values]
        elif row == "quantity":
            cells = [number(value, 0, lang) for value in values]
        else:
            cells = [f"${number(value, 0, lang)}" for value in values]
        mark = "**" if row in ("revenue_usd", "margin_usd") else ""
        cells = [f"{mark}{cell}{mark}" for cell in (words[str(row)], *cells)]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _hiring_table(con: duckdb.DuckDBPyConnection, lang: str) -> str:
    lines = [f"| {WORDS[lang]['hiring']} |", "|---|---|---|---:|---|---:|"]
    for row in ask(con, "hiring_plan").itertuples(index=False):
        cells = (
            row.site_code,
            translate(row.role_name, lang),
            month_name(row.from_month, lang),
            number(row.needed_fte, 1, lang),
            translate(row.decision, lang),
            f"${number(row.new_cost_2027_usd, 0, lang)}",
        )
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def memo(con: duckdb.DuckDBPyConnection, lang: str = "en", images: str = "img") -> str:
    """The decision memo in Markdown.

    Args:
        con: Open database.
        lang: ``en`` or ``es``.
        images: Folder of the figures, as seen from the memo.
    """
    found = {finding.slug: finding for finding in find(con)}
    years = budget_summary(con)
    people = found["hiring_plan"].values
    paces = ask(con, "hockey_stick")
    pace = paces.pivot(index="version_id", columns="pace", values="subjects_per_month")
    values = {
        "date": scalar(con, "SELECT as_of_date FROM settings").isoformat(),
        "images": images,
        "suffix": "" if lang == "en" else f".{lang}",
        "revenue": years.loc["revenue_usd", BASE_SCENARIO],
        "margin": years.loc["margin_usd", BASE_SCENARIO],
        "low": years.loc["revenue_usd", "Pessimistic"],
        "high": years.loc["revenue_usd", "Optimistic"],
        "hired": people["hired"],
        "covered": people["covered"],
        "hire_cost": people["cost"],
        "idle_site": people["site"],
        "idle_fte": people["free"],
        "to_sell": found["order_book"].values["next_missing"],
        "late_study": paces["study_code"].iloc[0],
        "pace_first": pace["Planned pace"].iloc[0],
        "pace_last": pace["Planned pace"].iloc[-1],
        "pace_low": pace["Real pace"].min(),
        "pace_high": pace["Real pace"].max(),
        "table": _summary_table(con, lang),
        "hiring": _hiring_table(con, lang),
    }
    sentences = {
        "budget": "budget_2027",
        "range": "scenario_drivers",
        "bridge": "revenue_bridge",
        "method": "method_backtest",
        "order_book": "order_book",
        "people": "hiring_plan",
        "idle": "idle_capacity",
        "late": "enrollment_deadlines",
        "blind": "blind_spots",
        "cancelled": "cancelled_study",
        "no_shows": "no_shows",
        "forms": "crf_backlog",
        "squeeze": "margin_squeeze",
    }
    values |= {name: found[slug].text[lang] for name, slug in sentences.items()}
    return write(template_text(f"memo.{lang}.md"), values, lang)


def write_case(con: duckdb.DuckDBPyConnection, folder: str | Path, lang: str = "en") -> list[Path]:
    """Write the workbook, the memo and its figures in a folder."""
    root = Path(folder)
    workbook = write_workbook(con, root / f"budget_2027_{lang}.xlsx", lang)
    figures = save_figures(con, root / "img", lang)
    document = root / MEMO_FILES[lang]
    document.write_text(memo(con, lang), encoding="utf-8", newline="\n")
    return [workbook, document, *figures]
