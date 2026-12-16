"""What the data says, and whether it is what the simulation hid. On the published database."""

from __future__ import annotations

import duckdb
import pytest

from planning_db.findings import FINDINGS, find
from planning_db.language import read_template
from planning_db.library import load_questions
from planning_db.recovery import Clue, recover


@pytest.fixture(scope="module")
def clues(full: duckdb.DuckDBPyConnection) -> list[Clue]:
    return recover(full)


def test_every_finding_has_its_question_and_its_sentences():
    assert set(FINDINGS) <= {question.slug for question in load_questions()}
    assert set(FINDINGS) == set(read_template("findings.toml"))


def test_every_finding_is_written_in_both_languages(full: duckdb.DuckDBPyConnection):
    findings = find(full)
    assert [f.slug for f in findings] == list(FINDINGS)
    for finding in findings:
        for lang in ("en", "es"):
            assert finding.headline[lang]
            assert "{" not in finding.headline[lang] + finding.text[lang]
        assert finding.text["en"] != finding.text["es"]


def test_the_new_method_is_better_than_the_old_one(full: duckdb.DuckDBPyConnection):
    values = {finding.slug: finding.values for finding in find(full)}
    assert values["method_backtest"]["new"] < values["method_backtest"]["old"] / 2
    assert values["budget_2027"]["low"] < values["budget_2027"]["middle"]
    assert values["budget_2027"]["middle"] < values["budget_2027"]["high"]


def test_the_sql_finds_everything_that_was_hidden(clues: list[Clue]):
    assert [clue.slug for clue in clues if not clue.is_found] == []
    assert {clue.slug for clue in clues} == set(read_template("truth.toml"))


def test_a_clue_can_be_missed():
    assert Clue("pace", "hockey_stick", 74.0, 70.0, 0.10).is_found
    assert not Clue("pace", "hockey_stick", 74.0, 60.0, 0.10).is_found
    assert not Clue("slowest_forms", "crf_backlog", "CMB", "ALB").is_found


def test_a_clue_explains_itself(clues: list[Clue]):
    pace = next(clue for clue in clues if clue.slug == "pace")
    assert pace.question == 22
    assert pace.describe("en")[1] == "74%"
    assert pace.describe("es")[1] == "74 %"
