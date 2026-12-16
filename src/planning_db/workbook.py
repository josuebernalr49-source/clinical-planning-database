"""The 2027 budget as an Excel workbook with a scenario selector.

The report sheets hold live formulas over two data sheets, so finance can change the scenario,
filter or extend the model without Python. Every formula is written together with its value: the
file shows the right numbers even in viewers that never recalculate (a phone, a mail preview).
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from functools import cached_property
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd
import xlsxwriter
from xlsxwriter.format import Format
from xlsxwriter.utility import xl_rowcol_to_cell
from xlsxwriter.worksheet import Worksheet

from planning_db.config import AS_OF, BASE_SCENARIO, SCENARIOS
from planning_db.database import read_report, scalar
from planning_db.findings import find
from planning_db.language import LANGUAGES, month_name, read_template, short_months, translate
from planning_db.library import ask, find_question

ACTUAL = "Actual"
BLUE, ORANGE, AQUA, GREY = "#257DE0", "#F47230", "#00B894", "#C2C2C2"


@dataclass(frozen=True)
class Formula:
    """An Excel expression and the value it must give."""

    text: str
    value: float | str

    def __add__(self, other: Formula) -> Formula:
        return Formula(f"{self.text}+{other.text}", self.value + other.value)

    def __sub__(self, other: Formula) -> Formula:
        return Formula(f"{self.text}-{other.text}", self.value - other.value)

    def over(self, other: Formula) -> Formula:
        """Division that shows 0 when there is nothing to divide by."""
        value = self.value / other.value if other.value else 0
        return Formula(f"IFERROR({self.text}/{other.text},0)", value)


@dataclass(frozen=True)
class Source:
    """A data sheet. The same filter builds a ``SUMIFS`` and the value that it returns."""

    table: str
    frame: pd.DataFrame

    def total(self, column: str, **where: Formula | str | int) -> Formula:
        """Sum of a column for the rows that match every condition."""
        parts = [f"{self.table}[{column}]"]
        rows = pd.Series(True, index=self.frame.index)
        for name, condition in where.items():
            if isinstance(condition, Formula):
                text, value = condition.text, condition.value
            else:
                value = condition
                text = f'"{value}"' if isinstance(value, str) else str(value)
            parts += [f"{self.table}[{name}]", text]
            rows &= self.frame[name] == value
        return Formula(f"SUMIFS({','.join(parts)})", float(self.frame.loc[rows, column].sum()))


class _Book:
    """The workbook under construction: formats, texts and the two data sources."""

    def __init__(self, con: duckdb.DuckDBPyConnection, path: Path, lang: str) -> None:
        self.con, self.lang, self.text = con, lang, read_template("workbook.toml")[lang]
        self.book = xlsxwriter.Workbook(str(path), {"default_date_format": "mmm yyyy"})
        self.book.set_properties(
            {"title": self.text["file"], "created": datetime(*AS_OF.timetuple()[:3])}
        )
        self.money = Source("Data", self._localized(read_report(con, "workbook_money")))
        self.people = Source("FTE", self._localized(read_report(con, "workbook_people")))
        self.actual = translate(ACTUAL, lang)
        self.scenarios = [translate(name, lang) for name in SCENARIOS]
        self.selected = Formula("Scenario", translate(BASE_SCENARIO, lang))

    def _localized(self, frame: pd.DataFrame) -> pd.DataFrame:
        for name in {"series", "role_name"} & set(frame.columns):
            frame[name] = frame[name].map(lambda value: translate(value, self.lang))
        return frame

    @cached_property
    def formats(self) -> dict[str, Format]:
        base = {"font_name": "Calibri", "font_size": 11, "valign": "vcenter"}
        line = {"bottom": 1, "bottom_color": "#E7E7E7"}
        numbers = {
            "integer": "#,##0",
            "usd": '"$"#,##0',
            "change": '+"$"#,##0;-"$"#,##0;"$"0',
            "pct": "0.0%",
            "change_pct": "+0.0%;-0.0%;0.0%",
            "fte": "0.0",
            "gap": "+0.0;-0.0;0.0",
            "pace": "0.0",
            "month": "mmm yyyy",
        }
        styles: dict[str, dict[str, Any]] = {
            "title": {"bold": True, "font_size": 20},
            "note": {"font_color": "#666666"},
            "section": {"bold": True, "font_size": 13},
            "label": {**line, "align": "left"},
            "indented": {**line, "indent": 1},
            "wrap": {**line, "text_wrap": True, "valign": "top"},
            "big": {**line, "bold": True, "font_size": 14, "valign": "top"},
            "head": {
                "bold": True,
                "bottom": 2,
                "bottom_color": "#191919",
                "align": "right",
                "text_wrap": True,
            },
            "head_left": {"bold": True, "bottom": 2, "bottom_color": "#191919", "text_wrap": True},
            "head_indented": {"bold": True, "bottom": 2, "bottom_color": "#191919", "indent": 1},
            "input": {"bold": True, "bg_color": "#FFF4CC", "border": 1, "border_color": "#F2A600"},
            "hidden": {"font_color": "#FFFFFF"},
        }
        styles |= {name: {**line, "num_format": code} for name, code in numbers.items()}
        for name in ("label", *numbers):
            styles[f"{name}_total"] = {**styles[name], "bold": True, "top": 1, "bottom": 0}
        return {name: self.book.add_format({**base, **style}) for name, style in styles.items()}

    def sheet(self, position: int, title: str, widths: Sequence[float], note: str) -> Worksheet:
        """A report sheet with its title."""
        sheet = self.book.add_worksheet(self.text["sheets"][position])
        sheet.hide_gridlines(2)
        sheet.set_landscape()
        sheet.set_paper(9)
        sheet.fit_to_pages(1, 1)
        for column, width in enumerate(widths):
            sheet.set_column(column, column, width)
        sheet.set_row(0, 30)
        sheet.write(0, 1, title, self.formats["title"])
        sheet.write(1, 1, note, self.formats["note"])
        return sheet

    def put(self, sheet: Worksheet, row: int, column: int, formula: Formula, style: str) -> Formula:
        """Write a formula with its value and return a reference to the cell."""
        sheet.write_formula(row, column, f"={formula.text}", self.formats[style], formula.value)
        return Formula(xl_rowcol_to_cell(row, column), formula.value)

    def header(self, sheet: Worksheet, row: int, names: Sequence[str], left: int = 1) -> None:
        """Column names; the first ``left`` ones describe the row and align to the left."""
        sheet.set_row(row, 32)
        for offset, name in enumerate(names):
            style = "head_left" if offset < left else "head"
            sheet.write(row, 1 + offset, name, self.formats[style])

    def estimate(self, column: str, **where: Formula | str | int) -> Formula:
        """2026: the executed months plus the December of the scenario."""
        done = self.money.total(column, series=self.actual, year=2026, **where)
        return done + self.money.total(column, series=self.selected, year=2026, **where)

    def budget(self, column: str, **where: Formula | str | int) -> Formula:
        """2027 in the selected scenario."""
        return self.money.total(column, series=self.selected, year=2027, **where)


def _result(book: _Book, sheet: Worksheet, row: int) -> int:
    text = book.text
    sheet.write(row, 1, text["result"], book.formats["section"])
    book.header(sheet, row + 1, ["", *text["columns"]])
    columns = ("quantity", "revenue_usd", "variable_cost_usd", "labor_usd", "margin_usd")
    cells: dict[str, list[Formula]] = {}
    for offset, (column, label) in enumerate(zip(columns, text["lines"], strict=False)):
        line = row + 2 + offset
        bold = "_total" if column == "margin_usd" else ""
        style = ("integer" if column == "quantity" else "usd") + bold
        sheet.write(line, 1, label, book.formats["label" + bold])
        past = book.put(
            sheet, line, 2, book.money.total(column, series=book.actual, year=2025), style
        )
        before = book.put(sheet, line, 3, book.estimate(column), style)
        after = book.put(sheet, line, 4, book.budget(column), style)
        change = after - before
        book.put(sheet, line, 5, change, "integer" if column == "quantity" else "change" + bold)
        book.put(
            sheet,
            line,
            6,
            Formula(f"({change.text})", change.value).over(before),
            "change_pct" + bold,
        )
        cells[column] = [past, before, after]
    line = row + 2 + len(columns)
    sheet.write(line, 1, text["lines"][-1], book.formats["label"])
    for column, (margin, revenue) in enumerate(
        zip(cells["margin_usd"], cells["revenue_usd"], strict=True)
    ):
        book.put(sheet, line, 2 + column, margin.over(revenue), "pct")
    sheet.write(line + 1, 1, text["estimate"], book.formats["note"])
    sheet.write(line + 2, 1, text["labor"], book.formats["note"])
    return line + 4


def _scenarios(book: _Book, sheet: Worksheet, row: int) -> int:
    sheet.write(row, 1, book.text["scenarios"], book.formats["section"])
    book.header(sheet, row + 1, ["", *book.text["scenario_columns"]])
    for offset, name in enumerate(book.scenarios):
        line = row + 2 + offset
        sheet.write(line, 1, name, book.formats["label"])
        here = Formula(f"$B{line + 1}", name)
        total = book.money.total
        revenue = book.put(sheet, line, 2, total("revenue_usd", series=here, year=2027), "usd")
        for column, status in ((3, "Backlog"), (4, "Pipeline")):
            part = total("revenue_usd", series=here, year=2027, study_status=status)
            book.put(sheet, line, column, part, "usd")
        margin = book.put(sheet, line, 5, total("margin_usd", series=here, year=2027), "usd")
        book.put(sheet, line, 6, margin.over(revenue), "pct")
        people = book.people.total("fte_required", series=here)
        book.put(sheet, line, 7, Formula(f"{people.text}/12", people.value / 12), "fte")
    return line + 2


def _breakdown(
    book: _Book,
    sheet: Worksheet,
    row: int,
    title: str,
    items: Sequence[tuple[str, dict[str, Any]]],
) -> tuple[int, int]:
    """Revenue and margin by study, site or month. Returns the first and the last item row."""
    sheet.write(row, 1, title, book.formats["section"])
    book.header(sheet, row + 1, ["", *book.text["breakdown"]])
    first = row + 2
    totals = {2: 0.0, 3: 0.0, 4: 0.0, 5: 0.0}
    for offset, (label, where) in enumerate(items):
        line = first + offset
        sheet.write(line, 1, label, book.formats["label"])
        before = book.put(sheet, line, 2, book.estimate("revenue_usd", **where), "usd")
        after = book.put(sheet, line, 3, book.budget("revenue_usd", **where), "usd")
        change = book.put(sheet, line, 4, after - before, "change")
        margin = book.put(sheet, line, 5, book.budget("margin_usd", **where), "usd")
        book.put(sheet, line, 6, margin.over(after), "pct")
        for column, cell in ((2, before), (3, after), (4, change), (5, margin)):
            totals[column] += cell.value
    last = first + len(items) - 1
    line = last + 1
    sheet.write(line, 1, book.text["total"], book.formats["label_total"])
    sums = {}
    for column, value in totals.items():
        cells = f"{xl_rowcol_to_cell(first, column)}:{xl_rowcol_to_cell(last, column)}"
        style = "change_total" if column == 4 else "usd_total"
        sums[column] = book.put(sheet, line, column, Formula(f"SUM({cells})", value), style)
    book.put(sheet, line, 6, sums[5].over(sums[3]), "pct_total")
    return first, last


def _comparison_chart(book: _Book, title: str, name: str, first: int, last: int, kind: str) -> Any:
    chart = book.book.add_chart({"type": kind})
    for column, label, color in (
        (2, book.text["breakdown"][0], GREY),
        (3, book.text["breakdown"][1], BLUE),
    ):
        chart.add_series(
            {
                "name": label,
                "categories": [name, first, 1, last, 1],
                "values": [name, first, column, last, column],
                "fill": {"color": color},
                "gap": 60,
                "overlap": -5,
            }
        )
    _quiet(chart, title)
    return chart


def _quiet(chart: Any, title: str, number_format: str = '"$"#,##0') -> None:
    """The house style of a chart: small title, legend on top, hairline grid."""
    font = {"name": "Calibri", "size": 10, "color": "#666666"}
    chart.set_title({"name": title, "name_font": {"name": "Calibri", "size": 12}, "overlay": False})
    chart.set_legend({"position": "top", "font": font})
    chart.set_chartarea({"border": {"none": True}})
    chart.set_x_axis({"num_font": font, "line": {"color": GREY}})
    grid = {"visible": True, "line": {"color": "#E7E7E7", "width": 0.75}}
    chart.set_y_axis(
        {
            "num_font": font,
            "num_format": number_format,
            "line": {"none": True},
            "major_gridlines": grid,
        }
    )


def _budget_sheet(book: _Book) -> None:
    text, lang = book.text, book.lang
    cutoff = scalar(book.con, "SELECT cutoff_month FROM settings")
    note = text["subtitle"].format(cutoff=month_name(cutoff, lang))
    sheet = book.sheet(0, text["title"], (2, 26, 15, 15, 15, 15, 15, 15, 3), note)
    sheet.write(3, 1, text["scenario"], book.formats["section"])
    sheet.write(3, 2, book.selected.value, book.formats["input"])
    sheet.data_validation(3, 2, 3, 2, {"validate": "list", "source": book.scenarios})
    sheet.write(3, 3, text["hint"], book.formats["note"])
    book.book.define_name("Scenario", f"='{text['sheets'][0]}'!$C$4")

    row = _result(book, sheet, 5)
    row = _scenarios(book, sheet, row)
    recent = book.money.frame[book.money.frame["year"] >= 2026]
    plan = recent[(recent["year"] == 2027) & (recent["series"] == book.selected.value)]
    size = plan.groupby("study_code")["revenue_usd"].sum()
    studies = sorted(recent["study_code"].unique(), key=lambda s: (-size.get(s, 0.0), s))
    sites = sorted(recent["site_code"].unique())
    months = short_months(lang)
    blocks = (
        ("by_study", [(s, {"study_code": s}) for s in studies], text["chart_study"]),
        ("by_site", [(s, {"site_code": s}) for s in sites], None),
        (
            "by_month",
            [(m, {"month_number": i}) for i, m in enumerate(months, 1)],
            text["chart_month"],
        ),
    )
    for name, items, chart_title in blocks:
        first, last = _breakdown(book, sheet, row, text[name], items)
        if chart_title:
            chart = _comparison_chart(book, chart_title, text["sheets"][0], first, last, "column")
            chart.set_size({"width": 620, "height": 300})
            sheet.insert_chart(5 if name == "by_month" else 23, 9, chart)
        row = last + 3
    sheet.freeze_panes(4, 0)


def _staffing_sheet(book: _Book) -> None:
    text, people = book.text, book.people
    sheet = book.sheet(1, text["staffing"], (2, 26, *[11] * 13), text["staffing_hint"])
    sheet.write(3, 1, text["scenario"], book.formats["section"])
    book.put(sheet, 3, 2, book.selected, "label")

    sheet.write(5, 1, text["heat"], book.formats["section"])
    book.header(sheet, 6, ["", *short_months(book.lang), text["average"]])
    sites = sorted(people.frame["site_code"].unique())
    for offset, site in enumerate([*sites, None]):
        line, style = 7 + offset, "gap" if site else "gap_total"
        sheet.write(
            line, 1, site or text["total"], book.formats["label" if site else "label_total"]
        )
        where = {"site_code": site} if site else {}
        values = [
            book.put(
                sheet, line, 1 + month,
                people.total("fte_gap", series=book.selected, month_number=month, **where), style,
            ).value
            for month in range(1, 13)
        ]  # fmt: skip
        cells = f"{xl_rowcol_to_cell(line, 2)}:{xl_rowcol_to_cell(line, 13)}"
        book.put(sheet, line, 14, Formula(f"AVERAGE({cells})", sum(values) / 12), style)
    sheet.conditional_format(
        7, 2, 6 + len(sites), 13,
        {
            "type": "3_color_scale",
            "min_type": "num", "min_value": -10, "min_color": "#84B9F3",
            "mid_type": "num", "mid_value": 0, "mid_color": "#F1F1EF",
            "max_type": "num", "max_value": 3, "max_color": "#F9B48F",
        },
    )  # fmt: skip

    row = 9 + len(sites) + 1
    sheet.write(row, 1, text["by_job"], book.formats["section"])
    book.header(sheet, row + 1, ["", *text["job_columns"]])
    jobs = list(dict.fromkeys(people.frame["role_name"]))
    for offset, job in enumerate([*jobs, None]):
        line, end = row + 2 + offset, "" if job else "_total"
        sheet.write(line, 1, job or text["total"], book.formats[f"label{end}"])
        where = {"role_name": job} if job else {}
        cells = []
        for column, name in ((2, "fte_required"), (3, "fte_available")):
            total = people.total(name, series=book.selected, **where)
            average = Formula(f"{total.text}/12", total.value / 12)
            cells.append(book.put(sheet, line, column, average, f"fte{end}"))
        book.put(sheet, line, 4, cells[0] - cells[1], f"gap{end}")
        book.put(sheet, line, 5, cells[0].over(cells[1]), f"pct{end}")

    row = line + 2
    scenario = translate(BASE_SCENARIO, book.lang)
    sheet.write(row, 1, text["decisions"].format(scenario=scenario), book.formats["section"])
    names = text["decision_columns"]
    plan = ask(book.con, "hiring_plan")
    styles = ("label", "label", "month", "month", "fte", "fte", "indented", "usd")
    heads = {"label": "head_left", "indented": "head_indented"}
    # The job and the decision are long texts: each one takes two columns of the grid.
    places = (1, 2, 4, 5, 6, 7, 8, 10)
    sheet.set_row(row + 1, 32)
    for place, name, style in zip(places, names, styles, strict=True):
        sheet.write(row + 1, place, name, book.formats[heads.get(style, "head")])
        if name in (names[1], names[6]):
            sheet.write_blank(row + 1, place + 1, None, book.formats["head"])
    for line, item in enumerate(plan.itertuples(index=False), row + 2):
        values = (
            item.site_code,
            translate(item.role_name, book.lang),
            item.from_month,
            item.to_month,
            item.average_gap_fte,
            item.needed_fte,
            translate(item.decision, book.lang),
            item.new_cost_2027_usd,
        )
        for place, value, style in zip(places, values, styles, strict=True):
            value = value.to_pydatetime() if isinstance(value, pd.Timestamp) else value
            sheet.write(line, place, value, book.formats[style])
            if place in (2, 8):
                sheet.write_blank(line, place + 1, None, book.formats["label"])
    sheet.freeze_panes(4, 2)


def _year_sheet(book: _Book) -> None:
    text, name = book.text, book.text["sheets"][2]
    sheet = book.sheet(2, text["year"], (2, 34, 16, 16, 3, 10, 10, 10, 10), "")
    sheet.write(3, 1, text["bridge"], book.formats["section"])
    book.header(sheet, 4, text["bridge_columns"])
    bridge = ask(book.con, "revenue_bridge")
    amounts, level = [], 0.0
    for offset, item in enumerate(bridge.itertuples(index=False)):
        line = 5 + offset
        is_total = offset in (0, len(bridge) - 1)
        end = "_total" if is_total else ""
        sheet.write(line, 1, translate(item.step, book.lang), book.formats[f"label{end}"])
        style = "usd_total" if is_total else "change"
        sheet.write(line, 2, item.amount_usd, book.formats[style])
        amounts.append(Formula(f"C{line + 1}", item.amount_usd))
        share = Formula(f"C{line + 1}/$C$6", item.amount_usd / bridge["amount_usd"].iloc[0])
        book.put(sheet, line, 3, share, f"pct{end}")
        # Helper columns of the waterfall: an invisible base and the visible block.
        base = 0.0 if is_total else min(level, level + item.amount_usd)
        helper = (
            base,
            item.amount_usd if is_total else 0.0,
            abs(item.amount_usd) if not is_total else 0.0,
        )
        for column, value in enumerate(helper, 5):
            sheet.write(line, column, value, book.formats["hidden"])
        level = item.amount_usd if is_total else level + item.amount_usd
    check = amounts[0] + amounts[1] + amounts[2] + amounts[3] - amounts[4]
    last = 4 + len(bridge)
    sheet.write(last + 1, 1, text["bridge_check"], book.formats["note"])
    book.put(
        sheet, last + 1, 2, Formula(f"ROUND({check.text},-1)", round(check.value, -1) + 0.0), "usd"
    )
    chart = book.book.add_chart({"type": "column", "subtype": "stacked"})
    for column, color in ((5, None), (6, BLUE), (7, ORANGE)):
        series = {
            "categories": [name, 5, 1, last, 1],
            "values": [name, 5, column, last, column],
            "gap": 60,
        }
        chart.add_series(series | {"fill": {"color": color} if color else {"none": True}})
    _quiet(chart, text["bridge"])
    chart.set_legend({"none": True})
    chart.set_size({"width": 620, "height": 290})
    sheet.insert_chart(3, 9, chart)

    row = last + 4
    paces = ask(book.con, "hockey_stick")
    paces = paces.pivot(index="version_id", columns="pace", values="subjects_per_month")
    first = _small_table(book, sheet, row, "pace", paces[["Planned pace", "Real pace"]], "pace")
    chart = book.book.add_chart({"type": "column"})
    for column, color in ((2, BLUE), (3, ORANGE)):
        chart.add_series(
            {
                "name": text["pace_columns"][column - 1],
                "categories": [name, first, 1, first + len(paces) - 1, 1],
                "values": [name, first, column, first + len(paces) - 1, column],
                "fill": {"color": color},
                "gap": 60,
                "overlap": -5,
            }
        )
    _quiet(chart, text["pace"], "0")
    chart.set_size({"width": 620, "height": 290})
    sheet.insert_chart(19, 9, chart)

    errors = ask(book.con, "method_backtest")
    errors = errors.pivot(index="study_code", columns="method", values="wape_pct") / 100
    errors = errors.sort_index(key=lambda names: [(n == "All studies", n) for n in names])
    errors.index = [translate(study, book.lang) for study in errors.index]
    _small_table(
        book, sheet, first + len(paces) + 2, "method", errors[["Contract pace", "Run rate"]], "pct"
    )


def _small_table(
    book: _Book, sheet: Worksheet, row: int, name: str, frame: pd.DataFrame, style: str
) -> int:
    """A titled table of plain values. Returns its first data row."""
    sheet.write(row, 1, book.text[name], book.formats["section"])
    book.header(sheet, row + 1, book.text[f"{name}_columns"])
    for line, (label, values) in enumerate(frame.iterrows(), row + 2):
        sheet.write(line, 1, label, book.formats["label"])
        for column, value in enumerate(values, 2):
            sheet.write(line, column, value, book.formats[style])
    return row + 2


def _findings_sheet(book: _Book) -> None:
    text, lang = book.text, book.lang
    sheet = book.sheet(3, text["findings"], (2, 20, 90, 60), "")
    book.header(sheet, 3, text["findings_columns"], left=3)
    for line, finding in enumerate(find(book.con), 4):
        question = find_question(finding.slug)
        sheet.set_row(line, 50)
        sheet.write(line, 1, finding.headline[lang], book.formats["big"])
        sheet.write(line, 2, finding.text[lang], book.formats["wrap"])
        sheet.write(line, 3, f"{question.number}. {question.title[lang]}", book.formats["wrap"])


def _data_sheet(book: _Book, position: int, source: Source) -> None:
    """The rows behind the formulas, as a native Excel table."""
    sheet = book.book.add_worksheet(book.text["sheets"][position])
    frame = source.frame
    month = book.book.add_format({"num_format": "mmm yyyy"})
    amount = book.book.add_format({"num_format": "#,##0.00"})
    columns = [
        {
            "header": name,
            "format": month
            if name == "month"
            else amount
            if frame[name].dtype.kind == "f"
            else None,
        }
        for name in frame.columns
    ]
    rows = [
        [v.to_pydatetime() if isinstance(v, pd.Timestamp) else v for v in row]
        for row in frame.itertuples(index=False)
    ]
    options = {
        "name": source.table,
        "columns": columns,
        "data": rows,
        "style": "Table Style Light 1",
    }
    sheet.add_table(0, 0, len(rows), len(columns) - 1, options)
    sheet.set_column(0, len(columns) - 1, 16)
    sheet.freeze_panes(1, 0)


def write_workbook(con: duckdb.DuckDBPyConnection, path: str | Path, lang: str = "en") -> Path:
    """Write the budget workbook.

    Args:
        con: Open database.
        path: Target ``.xlsx`` file.
        lang: ``en`` or ``es``.
    """
    if lang not in LANGUAGES:
        raise ValueError(f"Unknown language {lang!r}; choose one of {LANGUAGES}")
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    book = _Book(con, target, lang)
    sheets: tuple[Callable[[_Book], None], ...] = (
        _budget_sheet,
        _staffing_sheet,
        _year_sheet,
        _findings_sheet,
    )
    for build in sheets:
        build(book)
    _data_sheet(book, 4, book.money)
    _data_sheet(book, 5, book.people)
    book.book.close()
    return target
