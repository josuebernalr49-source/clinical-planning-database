"""Static charts of the case study, in English and Spanish.

The colors are a validated categorical set used in a fixed order: each one belongs to an entity and
never changes between charts. Every figure has its numbers next to it, in the memo or the workbook.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import duckdb
import matplotlib as mpl
import numpy as np
from matplotlib.axes import Axes
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.figure import Figure
from matplotlib.ticker import FuncFormatter

from planning_db.language import (
    money,
    number,
    percent,
    read_template,
    short_months,
    translate,
    write,
)
from planning_db.library import ask

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK_SOFT, GRID, BASELINE = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
DIVERGING = LinearSegmentedColormap.from_list("gap", ["#519ced", "#f1f1ef", "#f58a52"])
STYLE = {
    "font.family": "sans-serif",
    "font.sans-serif": ["Segoe UI", "Helvetica Neue", "Arial", "DejaVu Sans"],
    "font.size": 10,
    "text.color": INK,
    "axes.titlesize": 13,
    "axes.titleweight": "semibold",
    "axes.titlelocation": "left",
    "axes.labelcolor": INK_SOFT,
    "axes.edgecolor": BASELINE,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.spines.left": False,
    "axes.grid": True,
    "axes.grid.axis": "y",
    "axes.axisbelow": True,
    "grid.color": GRID,
    "xtick.color": INK_SOFT,
    "ytick.color": INK_SOFT,
    "xtick.major.size": 0,
    "ytick.major.size": 0,
    "legend.frameon": False,
    "legend.labelcolor": INK_SOFT,
    "savefig.dpi": 160,
    "savefig.bbox": "tight",
}


def _axes(title: str, height: float, legend: bool = True) -> tuple[Figure, Axes]:
    """One plot with its title; ``legend`` leaves room for a legend between both."""
    figure = Figure(figsize=(8.6, height))
    axes = figure.subplots()
    axes.set_title(title, pad=30 if legend else 12)
    return figure, axes


def _note(axes: Axes, text: str, x: float, y: float, **style: Any) -> None:
    """A short text just above a point."""
    style = {"ha": "center", "fontsize": 9, **style}
    axes.annotate(text, (x, y), (0, 4), textcoords="offset points", **style)


def _legend(axes: Axes, columns: int) -> None:
    axes.legend(
        loc="lower left",
        bbox_to_anchor=(0, 1),
        ncols=columns,
        borderaxespad=0.2,
        handlelength=1,
    )


def _money_axis(axes: Axes, lang: str) -> None:
    axes.yaxis.set_major_formatter(
        FuncFormatter(lambda value, _: money(value, lang) if value else "$0")
    )


def order_book(con: duckdb.DuckDBPyConnection, lang: str, text: dict[str, str]) -> Figure:
    """Revenue by year, split by how certain it is, against the size of 2026."""
    table = ask(con, "order_book")
    parts = table.pivot(index="year", columns="source", values="revenue_usd").fillna(0.0)
    totals = parts.sum(axis=1)
    fall = 100 * (1 - totals[2028] / totals[2026])
    figure, axes = _axes(write(text["order_book"], {"fall": fall}, lang), 4.2)
    base = np.zeros(len(parts))
    for source, color in (("Executed", BLUE), ("Backlog", ORANGE), ("Pipeline", AQUA)):
        values = parts[source].to_numpy()
        style = {"color": color, "edgecolor": "white", "linewidth": 1.5}
        axes.bar(parts.index, values, 0.66, base, label=text[source.lower()], **style)
        base += values
    for year, total in totals.items():
        _note(axes, money(total, lang), year, total)
    axes.axhline(totals[2026], color=INK_SOFT, linewidth=1.2, linestyle=(0, (4, 3)), zorder=0)
    label = write(text["size"], {"size": totals[2026]}, lang)
    _note(axes, label, parts.index.max() + 0.4, totals[2026], ha="right", color=INK_SOFT)
    axes.set_xticks(parts.index)
    axes.set_ylim(0, 1.12 * totals.max())
    _money_axis(axes, lang)
    _legend(axes, 3)
    return figure


def revenue_bridge(con: duckdb.DuckDBPyConnection, lang: str, text: dict[str, str]) -> Figure:
    """Waterfall from the 2026 budget to the real revenue."""
    table = ask(con, "revenue_bridge")
    figure, axes = _axes(text["revenue_bridge"], 3.8, legend=False)
    top, last, level = table["amount_usd"].max(), len(table) - 1, 0.0
    for position, row in enumerate(table.itertuples(index=False)):
        amount = row.amount_usd
        if position in (0, last):
            color, bottom, height, level = BLUE, 0.0, amount, amount
        else:
            color = ORANGE if amount < 0 else AQUA
            bottom, level = min(level, level + amount), level + amount
            height = max(abs(amount), 0.004 * top)  # a tiny step is still visible
        axes.bar(position, height, 0.6, bottom, color=color)
        label = f"{money(amount, lang)} ({percent(row.of_budget_pct, lang)})"
        _note(axes, label, position, bottom + height)
        if position < last:
            axes.plot([position + 0.3, position + 0.7], [level, level], color=BASELINE, linewidth=1)
    axes.set_xticks(range(len(table)), [translate(step, lang) for step in table["step"]])
    axes.set_ylim(0, 1.12 * top)
    _money_axis(axes, lang)
    return figure


def hockey_stick(con: duckdb.DuckDBPyConnection, lang: str, text: dict[str, str]) -> Figure:
    """Enrollment pace that each plan needed, against the pace that the study really had."""
    answer = ask(con, "hockey_stick")
    table = answer.pivot(index="version_id", columns="pace", values="subjects_per_month")
    title = write(text["hockey_stick"], {"study": answer["study_code"].iloc[0]}, lang)
    figure, axes = _axes(title, 3.8)
    places = np.arange(len(table))
    for shift, pace, name, color in (
        (-0.19, "Planned pace", "planned", BLUE),
        (0.19, "Real pace", "real", ORANGE),
    ):
        values = table[pace].to_numpy()
        axes.bar(places + shift, values, 0.36, color=color, label=text[name])
        for place, value in zip(places + shift, values, strict=True):
            _note(axes, number(value, 0, lang), place, value)
    axes.set_xticks(places, table.index)
    axes.set_ylabel(text["subjects"])
    _legend(axes, 2)
    return figure


def capacity_2027(con: duckdb.DuckDBPyConnection, lang: str, text: dict[str, str]) -> Figure:
    """Heat map of the staffing gap by site and month."""
    gap = ask(con, "capacity_2027").pivot(index="site_code", columns="month", values="fte_gap")
    values = gap.to_numpy()
    figure, axes = _axes(text["capacity_2027"], 3.0, legend=False)
    norm = TwoSlopeNorm(0, min(values.min(), -1), max(values.max(), 1) * 2.5)
    axes.pcolormesh(values, cmap=DIVERGING, norm=norm, edgecolors="white", linewidth=2)
    for (row, column), value in np.ndenumerate(values):
        label = ("+" if value > 0 else "") + number(value, 1, lang)
        axes.text(column + 0.5, row + 0.5, label, ha="center", va="center", fontsize=9)
    axes.set_xticks(np.arange(12) + 0.5, short_months(lang))
    axes.set_yticks(np.arange(len(gap)) + 0.5, gap.index)
    axes.xaxis.tick_top()
    axes.invert_yaxis()
    axes.grid(False)
    axes.spines[:].set_visible(False)
    return figure


FIGURES: dict[str, Callable[[duckdb.DuckDBPyConnection, str, dict[str, str]], Figure]] = {
    "order_book": order_book,
    "revenue_bridge": revenue_bridge,
    "hockey_stick": hockey_stick,
    "capacity_2027": capacity_2027,
}


def save_figures(
    con: duckdb.DuckDBPyConnection, folder: str | Path, lang: str = "en"
) -> list[Path]:
    """Write every figure as a PNG. The Spanish ones end in ``.es.png``."""
    root = Path(folder)
    root.mkdir(parents=True, exist_ok=True)
    text = read_template("figures.toml")[lang]
    suffix = "" if lang == "en" else f".{lang}"
    paths = []
    with mpl.rc_context(STYLE):
        for name, draw in FIGURES.items():
            path = root / f"{name}{suffix}.png"
            draw(con, lang, text).savefig(path, metadata={"Software": None})
            paths.append(path)
    return paths
