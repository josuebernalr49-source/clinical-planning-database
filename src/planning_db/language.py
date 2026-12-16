"""Numbers, dates, names and sentences in English and Spanish."""

from __future__ import annotations

import string
import tomllib
from collections.abc import Mapping
from decimal import ROUND_HALF_UP, Decimal
from functools import cache
from importlib.resources import files
from typing import Any

import pandas as pd

LANGUAGES: tuple[str, ...] = ("en", "es")
_SPANISH_MARKS = str.maketrans(",.", ".,")
_MONTHS: dict[str, tuple[str, ...]] = {
    "en": (
        *("January", "February", "March", "April", "May", "June"),
        *("July", "August", "September", "October", "November", "December"),
    ),
    "es": (
        *("enero", "febrero", "marzo", "abril", "mayo", "junio"),
        *("julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"),
    ),
}
# The database is in English; these are its values in the Spanish reports.
_SPANISH: dict[str, str] = {
    "Pessimistic": "Pesimista",
    "Conservative": "Conservador",
    "Optimistic": "Optimista",
    "Actual": "Real",
    "Budget": "Presupuesto",
    "Volume": "Volumen",
    "Mix": "Mezcla",
    "Price": "Precio",
    "Hire": "Contratar",
    "All studies": "Todos los estudios",
    "Principal Investigator": "Investigador principal",
    "Sub-Investigator": "Subinvestigador",
    "Study Nurse": "Enfermería",
    "Study Coordinator": "Coordinación de estudio",
    "Pharmacist": "Farmacia",
    "Lab Technician": "Laboratorio",
    "Data Entry Specialist": "Digitación",
    "Call Center Agent": "Call center",
}


def translate(value: str, lang: str = "en") -> str:
    """A value of the database in the language of the reader."""
    if lang == "en":
        return value
    if value.startswith("Cover from "):
        return value.replace("Cover from", "Cubrir desde")
    return _SPANISH.get(value, value)


def number(value: float, decimals: int = 0, lang: str = "en") -> str:
    """``1,234.5`` in English, ``1.234,5`` in Spanish. Halves go up, as in SQL and Excel."""
    exact = Decimal(str(float(value))).quantize(Decimal(1).scaleb(-decimals), ROUND_HALF_UP)
    text = f"{exact + 0:,.{decimals}f}"  # adding zero turns -0 into 0
    return text.translate(_SPANISH_MARKS) if lang == "es" else text


def percent(value: float, lang: str = "en", decimals: int = 1) -> str:
    """``12.3%`` or ``12,3 %``."""
    return number(value, decimals, lang) + ("%" if lang == "en" else " %")


def money(value: float, lang: str = "en") -> str:
    """Dollars with the right size: ``$8.0M``, ``$140k`` or ``-$950``."""
    sign, size = ("-" if value < 0 else ""), abs(value)
    if size >= 1e6:
        return f"{sign}${number(size / 1e6, 1, lang)}M"
    if size >= 1e4:
        return f"{sign}${number(size / 1e3, 0, lang)}k"
    return f"{sign}${number(size, 0, lang)}"


def month_name(value: object, lang: str = "en") -> str:
    """``June 2027`` or ``junio de 2027``."""
    date = pd.Timestamp(value)
    name = _MONTHS[lang][date.month - 1]
    return f"{name} {date.year}" if lang == "en" else f"{name} de {date.year}"


def short_months(lang: str = "en") -> list[str]:
    """``Jan`` to ``Dec``, or ``ene`` to ``dic``."""
    return [name[:3] for name in _MONTHS[lang]]


class _Writer(string.Formatter):
    """``str.format`` with the formats of the reports: ``{gap:money}``, ``{share:pct0}``..."""

    def __init__(self, lang: str) -> None:
        self.lang = lang

    def format_field(self, value: Any, format_spec: str) -> str:
        if format_spec == "money":
            return money(value, self.lang)
        if format_spec == "month":
            return month_name(value, self.lang)
        if format_spec in ("pct0", "pct1"):
            return percent(value, self.lang, int(format_spec[-1]))
        if format_spec in ("n0", "n1"):
            return number(value, int(format_spec[-1]), self.lang)
        return super().format_field(value, format_spec)


def write(template: str, values: Mapping[str, Any], lang: str = "en") -> str:
    """Fill a sentence with numbers, written as the reader of that language expects them."""
    return _Writer(lang).vformat(template, (), values)


def template_text(name: str) -> str:
    """Text of a packaged template."""
    return (files("planning_db") / "templates" / name).read_text(encoding="utf-8")


@cache
def read_template(name: str) -> dict[str, Any]:
    """A packaged TOML file with the texts of a report."""
    return tomllib.loads(template_text(name))
