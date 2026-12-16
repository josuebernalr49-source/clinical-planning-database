"""The command line, used as a person would."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from conftest import NOT_TYPED

from planning_db import __version__
from planning_db.cli import main


@pytest.fixture
def run(small_path: Path, capsys: pytest.CaptureFixture[str]):
    """Run a command on the small database and return its exit code and what it printed."""

    def command(name: str, *arguments: object) -> tuple[int, str]:
        code = main([name, "--db", str(small_path), *map(str, arguments)])
        return code, capsys.readouterr().out

    return command


def test_build_and_check(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    path = tmp_path / "planning.duckdb"
    assert main(["-v", "build", "--db", str(path), "--scale", "0.05"]) == 0
    assert "rows" in capsys.readouterr().out
    assert main(["check", "--db", str(path)]) == 0
    assert "18 checks, 0 errors, 3 warnings" in capsys.readouterr().out


def test_a_failed_check_is_an_error(scratch, monkeypatch, capsys: pytest.CaptureFixture[str]):
    class Broken:
        """The breakable database, which stays open for the other tests."""

        def __enter__(self):
            return scratch

        def __exit__(self, *_) -> None: ...

    scratch.execute(f"UPDATE appointment SET {NOT_TYPED} WHERE appointment_id < 100")
    monkeypatch.setattr("planning_db.cli.open_database", lambda path: Broken())
    assert main(["check"]) == 1
    output = capsys.readouterr().out
    assert "ERROR" in output
    assert "appointment_id" in output  # it shows some of the bad rows


def test_questions(capsys: pytest.CaptureFixture[str]):
    assert main(["questions"]) == 0
    assert "26" in capsys.readouterr().out
    assert main(["questions", "--area", "money", "--lang", "es"]) == 0
    output = capsys.readouterr().out
    assert "Dinero" in output
    assert "Personal" not in output


def test_ask(run, tmp_path: Path):
    code, output = run("ask", "13")
    assert code == 0
    assert "Conservative" in output
    assert run("ask", "budget_2027", "--sql")[1].startswith("SELECT")
    file = tmp_path / "new" / "answer.csv"
    assert run("ask", "13", "--csv", file)[0] == 0
    assert "revenue_usd" in pd.read_csv(file).columns


def test_findings(run):
    code, output = run("findings", "--lang", "es")
    assert code == 0
    assert output.count("\n") == 13


@pytest.mark.parametrize("target", ["parquet", "csv", "workforce-capacity-planner"])
def test_export(run, tmp_path: Path, target: str):
    assert run("export", target, "--out", tmp_path, "--rows", 10)[0] == 0
    assert list(tmp_path.iterdir())


def test_case_and_site(run, tmp_path: Path):
    assert "budget_2027_es.xlsx" in run("case", "--out", tmp_path / "case", "--lang", "es")[1]
    assert "http.server" in run("site", "--out", tmp_path / "site")[1]


def test_docs(run, tmp_path: Path):
    readme, book = tmp_path / "README.md", tmp_path / "docs" / "questions.md"
    for path in (readme, tmp_path / "README.es.md"):
        path.write_text(
            "".join(
                f"<!-- {block} -->\n<!-- /{block} -->\n"
                for block in ("size", "findings", "truth", "questions")
            ),
            encoding="utf-8",
        )
    assert run("docs", "--root", tmp_path)[0] == 0
    code, output = run("docs", "--root", tmp_path, "--check")
    assert (code, output.strip()) == (0, "Documentation is up to date")
    # A number that somebody changed by hand, and a page that somebody deleted.
    text = readme.read_text(encoding="utf-8")
    readme.write_text(text.replace("rows** in", "lines** in"), encoding="utf-8")
    book.unlink()
    code, output = run("docs", "--root", tmp_path, "--check")
    assert code == 1
    assert [line for line in output.splitlines() if line.startswith("Out of date")] == [
        f"Out of date: {book}",
        f"Out of date: {readme}",
    ]


def test_demo(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    assert main(["demo", "--out", str(tmp_path), "--scale", "0.1"]) == 0
    output = capsys.readouterr().out
    assert all(f"\n{step}. " in output for step in (2, 3, 4, 5))
    assert (tmp_path / "site" / "index.html").exists()
    assert (tmp_path / "case" / "budget_2027_en.xlsx").exists()


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["check", "--db", "nothing.duckdb"], "planning-db build"),
        (["ask", "99"], "No question '99'"),
        (["build", "--scale", "99"], "scale must be between"),
    ],
)
def test_a_mistake_is_explained(
    arguments: list[str], message: str, capsys: pytest.CaptureFixture[str]
):
    assert main(arguments) == 2
    assert message in capsys.readouterr().err


def test_version(capsys: pytest.CaptureFixture[str]):
    with pytest.raises(SystemExit):
        main(["--version"])
    assert capsys.readouterr().out.strip() == __version__
