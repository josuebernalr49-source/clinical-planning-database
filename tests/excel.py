"""A formula engine just big enough for the budget workbook.

It opens the file as Excel would: the formulas, the data tables and the cell with the scenario. The
results that the writer stored next to each formula are not used, so they can be checked too.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pandas as pd
from openpyxl import load_workbook
from openpyxl.cell import Cell

_TOKEN = re.compile(
    r"""
    (?P<text>"[^"]*")
    | (?P<table>\w+)\[(?P<column>\w+)\]
    | (?P<area>\$?[A-Z]+\$?\d+:\$?[A-Z]+\$?\d+)
    | (?P<cell>\$?[A-Z]+\$?\d+)\b
    | (?P<name>Scenario)\b
    """,
    re.VERBOSE,
)


class Excel:
    """The budget workbook, calculated from scratch.

    Args:
        path: The ``.xlsx`` file.
        scenario: What the reader chooses in the scenario cell (as it is by default).
    """

    def __init__(self, path: Path, scenario: str | None = None) -> None:
        self.book, self.stored = load_workbook(path), load_workbook(path, data_only=True)
        self.tables: dict[str, pd.DataFrame] = {}
        for sheet in self.book:
            for table in sheet.tables.values():
                head, *rows = [[cell.value for cell in row] for row in sheet[table.ref]]
                self.tables[table.name] = pd.DataFrame(rows, columns=head)
        place = self.book.defined_names["Scenario"].attr_text.replace("$", "")
        self.scenario = tuple(place.replace("'", "").split("!"))
        if scenario is not None:
            self.book[self.scenario[0]][self.scenario[1]] = scenario
        self._known: dict[tuple[str, str], Any] = {}

    def formulas(self) -> Iterator[tuple[str, Cell]]:
        """Every cell with a formula, with the name of its sheet."""
        for sheet in self.book:
            for row in sheet.iter_rows():
                for cell in row:
                    if isinstance(cell.value, str) and cell.value.startswith("="):
                        yield sheet.title, cell

    def value(self, sheet: str, place: str) -> Any:
        """The value of a cell after calculating everything it depends on."""
        key = (sheet, place.replace("$", ""))
        if key not in self._known:
            content = self.book[sheet][key[1]].value
            is_formula = isinstance(content, str) and content.startswith("=")
            self._known[key] = self._calculate(sheet, content[1:]) if is_formula else content
        return self._known[key]

    def _calculate(self, sheet: str, formula: str) -> Any:
        def area(text: str) -> list[float]:
            cells = self.book[sheet][text.replace("$", "")]
            return [self.value(sheet, cell.coordinate) for row in cells for cell in row]

        def column(table: str, name: str) -> pd.Series:
            return self.tables[table][name]

        def translate(match: re.Match) -> str:
            if match["text"] is not None:
                return repr(match["text"][1:-1])
            if match["table"] is not None:
                return f"column({match['table']!r}, {match['column']!r})"
            if match["area"] is not None:
                return f"area({match['area']!r})"
            return "scenario()" if match["name"] else f"cell({match['cell']!r})"

        source = _TOKEN.sub(translate, formula).replace("IFERROR(", "IFERROR(lambda: ")
        functions: dict[str, Callable | dict] = {
            "__builtins__": {},
            "SUMIFS": _sumifs,
            "SUM": sum,
            "AVERAGE": lambda values: sum(values) / len(values),
            "ROUND": round,
            "IFERROR": _iferror,
            "area": area,
            "column": column,
            "cell": lambda text: self.value(sheet, text),
            "scenario": lambda: self.value(*self.scenario),
        }
        return eval(source, functions)


def _sumifs(values: pd.Series, *conditions: Any) -> float:
    rows = pd.Series(True, index=values.index)
    for column, wanted in zip(conditions[::2], conditions[1::2], strict=True):
        rows &= column == wanted
    return float(values[rows].sum())


def _iferror(calculate: Callable[[], float], otherwise: float) -> float:
    try:
        return calculate()
    except ZeroDivisionError:
        return otherwise
