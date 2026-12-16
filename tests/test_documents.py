"""The memo, the figures and the documentation that is written from the data."""

from __future__ import annotations

import re
from pathlib import Path

import duckdb
import pytest

from planning_db.case import MEMO_FILES, budget_summary, memo, write_case
from planning_db.catalog import read_catalog
from planning_db.docs import (
    _anchor,
    data_dictionary,
    fill_blocks,
    outdated,
    question_book,
)
from planning_db.figures import FIGURES
from planning_db.language import LANGUAGES
from planning_db.library import load_questions

ROOT = Path(__file__).parents[1]
LINK = re.compile(r"\]\((?!https?:)([^)#\s]*)(?:#([^)\s]+))?\)")


@pytest.mark.parametrize("lang", LANGUAGES)
def test_the_case_is_complete(con: duckdb.DuckDBPyConnection, tmp_path: Path, lang: str):
    paths = write_case(con, tmp_path, lang)
    assert len(paths) == 2 + len(FIGURES)
    assert all(path.stat().st_size > 1000 for path in paths)
    assert all(path.read_bytes().startswith(b"\x89PNG") for path in paths[2:])
    text = (tmp_path / MEMO_FILES[lang]).read_text(encoding="utf-8")
    assert "{" not in text
    images = re.findall(r"!\[[^\]]+\]\(([^)]+)\)", text)
    assert len(images) == len(FIGURES)
    assert all((tmp_path / image).exists() for image in images)


def test_the_memo_shows_the_statement(con: duckdb.DuckDBPyConnection):
    revenue = budget_summary(con).loc["revenue_usd", "Conservative"]
    assert f"**${revenue:,.0f}**" in memo(con)
    assert f"**${revenue:,.0f}**".replace(",", ".") in memo(con, "es")


def test_the_dictionary_has_every_column(con: duckdb.DuckDBPyConnection):
    text = data_dictionary(con)
    for relation in read_catalog(con):
        assert f"### {relation.name}\n" in text
        for column in relation.columns:
            assert f"| `{column.name}` | {column.kind} |" in text


def test_the_question_book_has_every_question(con: duckdb.DuckDBPyConnection):
    text = question_book(con)
    for question in load_questions():
        assert f"### {question.number}. {question.title['en']}\n" in text
        assert question.sql.strip() in text


def test_a_block_is_replaced_and_the_rest_stays():
    text = "before\n<!-- size -->\nold\n<!-- /size -->\nafter\n"
    new = fill_blocks(text, {"size": r"1 \ 2"})
    assert new == "before\n<!-- size -->\n1 \\ 2\n<!-- /size -->\nafter\n"
    with pytest.raises(ValueError, match="truth"):
        fill_blocks(text, {"truth": ""})


def test_this_repository_is_up_to_date(full: duckdb.DuckDBPyConnection):
    """Every number in the documentation is the one in the published database."""
    assert outdated(full, ROOT) == [], "run `planning-db docs`"


def test_the_documentation_has_no_broken_links():
    pages = [*ROOT.glob("*.md"), *ROOT.glob("docs/**/*.md")]
    texts = {page.resolve(): page.read_text(encoding="utf-8") for page in pages}
    anchors = {
        path: {_anchor(title) for title in re.findall(r"^#+ (.+)$", text, re.MULTILINE)}
        for path, text in texts.items()
    }
    broken = []
    for page, text in texts.items():
        for target, anchor in LINK.findall(text):
            place = (page.parent / target).resolve() if target else page
            if not place.exists() or (anchor and anchor not in anchors.get(place, ())):
                broken.append(f"{page.name}: {target}#{anchor}")
    assert broken == []
