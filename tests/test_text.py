"""Numbers, names and tables as each reader expects them."""

from __future__ import annotations

import pandas as pd
import pytest

from planning_db.language import (
    money,
    month_name,
    number,
    percent,
    read_template,
    short_months,
    translate,
    write,
)
from planning_db.tables import format_answer, markdown_table, text_table


@pytest.mark.parametrize(
    ("value", "decimals", "english", "spanish"),
    [
        (1234.56, 1, "1,234.6", "1.234,6"),
        (163020.5, 0, "163,021", "163.021"),  # a half goes up, as in SQL and Excel
        (2.675, 2, "2.68", "2,68"),
        (-0.04, 1, "0.0", "0,0"),
        (-1500, 0, "-1,500", "-1.500"),
    ],
)
def test_numbers(value: float, decimals: int, english: str, spanish: str):
    assert number(value, decimals) == english
    assert number(value, decimals, "es") == spanish


def test_money_has_the_right_size():
    assert [money(v) for v in (8_041_234, 140_600, 950, 0)] == ["$8.0M", "$141k", "$950", "$0"]
    assert money(-1_500_000, "es") == "-$1,5M"


def test_percentages_months_and_names():
    assert percent(12.34) == "12.3%"
    assert percent(12.34, "es", 0) == "12 %"
    assert month_name("2027-06-01") == "June 2027"
    assert month_name("2027-06-01", "es") == "junio de 2027"
    assert short_months("es")[0] == "ene"
    assert translate("Conservative", "es") == "Conservador"
    assert translate("Cover from ALB", "es") == "Cubrir desde ALB"
    assert translate("ATLAS-301", "es") == "ATLAS-301"  # names stay as they are


def test_a_sentence_is_written_for_its_reader():
    values = {"gap": 1_863_000, "rate": 17.7, "cutoff": "2026-11-01", "n": 1107, "site": "ALB"}
    template = "{site}: {gap:money}, {rate:pct1}, {cutoff:month}, {n:n0}"
    assert write(template, values) == "ALB: $1.9M, 17.7%, November 2026, 1,107"
    assert write(template, values, "es") == "ALB: $1,9M, 17,7 %, noviembre de 2026, 1.107"


@pytest.mark.parametrize("name", ["workbook.toml", "figures.toml"])
def test_both_languages_have_the_same_texts(name: str):
    texts = read_template(name)
    assert set(texts["en"]) == set(texts["es"])
    for key, value in texts["en"].items():
        if isinstance(value, list):
            assert len(value) == len(texts["es"][key]), key


@pytest.fixture
def answer() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "year": [2026, 2027],
            "month": pd.to_datetime(["2026-12-01", None]),
            "first_day": pd.to_datetime(["2026-12-15", None]),
            "site_code": ["ALB", None],
            "revenue_usd": [1234.0, -5.0],
            "margin_pct": [12.34, None],
            "fte": [1.25, 2.0],
            "is_open": [True, False],
        }
    )


def test_every_column_has_its_format(answer: pd.DataFrame):
    first, second = format_answer(answer).to_numpy().tolist()
    assert first == ["2026", "Dec 2026", "2026-12-15", "ALB", "$1,234", "12.3%", "1.25", "True"]
    assert second == ["2027", "–", "–", "–", "-$5", "–", "2.00", "False"]


def test_a_name_alone_does_not_make_a_date():
    answer = pd.DataFrame({"subjects_per_month": [81.5, 59.0], "active_in_year": [1616, 41]})
    assert format_answer(answer).to_numpy().tolist() == [["81.5", "1,616"], ["59.0", "41"]]


def test_tables_align_the_numbers_to_the_right(answer: pd.DataFrame):
    lines = text_table(answer[["site_code", "revenue_usd"]]).splitlines()
    assert lines == [
        "site_code  revenue_usd",
        "---------  -----------",
        "ALB             $1,234",
        "–                  -$5",
    ]
    table = markdown_table(answer[["site_code", "revenue_usd"]], "es").splitlines()
    assert table[1:3] == ["|---|---:|", "| ALB | $1.234 |"]
    assert text_table(answer.head(0)) == "(no rows)"
