"""Answers as text: formatted values, console tables and Markdown tables."""

from __future__ import annotations

import re

import pandas as pd

from planning_db.language import number, short_months

_MONTH = re.compile(r"(^|_)month$|^contract_closes$")
_PLAIN = re.compile(r"^year$|(^|_)(number|id)$")
EMPTY = "–"


def _decimals(values: pd.Series, name: str) -> int:
    """Decimals that the whole column needs, so its numbers line up."""
    if name.endswith("_pct"):
        return 1
    for digits in (0, 1):
        if ((values - values.round(digits)).abs() < 1e-9).all():
            return digits
    return 2


def _format_column(values: pd.Series, name: str, lang: str) -> list[str]:
    if pd.api.types.is_datetime64_any_dtype(values):
        if _MONTH.search(name):
            names = short_months(lang)
            return [EMPTY if pd.isna(v) else f"{names[v.month - 1]} {v.year}" for v in values]
        return [EMPTY if pd.isna(v) else v.date().isoformat() for v in values]
    if not pd.api.types.is_numeric_dtype(values) or pd.api.types.is_bool_dtype(values):
        return [EMPTY if pd.isna(v) else str(v) for v in values]
    if _PLAIN.search(name):
        return [EMPTY if pd.isna(v) else f"{v:.0f}" for v in values]
    digits = _decimals(values.dropna(), name)
    texts = []
    for value in values:
        text = EMPTY if pd.isna(value) else number(value, digits, lang)
        if text != EMPTY and name.endswith("_usd"):
            text = f"-${text[1:]}" if text.startswith("-") else f"${text}"
        texts.append(f"{text}%" if text != EMPTY and name.endswith("_pct") else text)
    return texts


def format_answer(answer: pd.DataFrame, lang: str = "en") -> pd.DataFrame:
    """Every value as the reader expects it: ``$1,234``, ``12.3%``, ``Jan 2027``."""
    columns = {name: _format_column(answer[name], str(name), lang) for name in answer.columns}
    return pd.DataFrame(columns, dtype=object)


def _numeric(answer: pd.DataFrame) -> list[bool]:
    return [
        pd.api.types.is_numeric_dtype(answer[name]) and not pd.api.types.is_bool_dtype(answer[name])
        for name in answer.columns
    ]


def text_table(answer: pd.DataFrame, lang: str = "en") -> str:
    """A table for the console: text to the left, numbers to the right."""
    if answer.empty:
        return "(no rows)"
    shown, numeric = format_answer(answer, lang), _numeric(answer)
    rows = [list(map(str, shown.columns)), *shown.to_numpy().tolist()]
    widths = [max(len(row[i]) for row in rows) for i in range(len(numeric))]
    rows.insert(1, ["-" * width for width in widths])
    return "\n".join(
        "  ".join(
            cell.rjust(width) if right else cell.ljust(width)
            for cell, width, right in zip(row, widths, numeric, strict=True)
        ).rstrip()
        for row in rows
    )


def markdown_table(answer: pd.DataFrame, lang: str = "en") -> str:
    """A Markdown table with the numbers aligned to the right."""
    shown, numeric = format_answer(answer, lang), _numeric(answer)
    lines = [
        "| " + " | ".join(map(str, shown.columns)) + " |",
        "|" + "|".join("---:" if right else "---" for right in numeric) + "|",
    ]
    lines += ["| " + " | ".join(row) + " |" for row in shown.to_numpy().tolist()]
    return "\n".join(lines)
