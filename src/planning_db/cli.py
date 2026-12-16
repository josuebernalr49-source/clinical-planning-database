"""Command line: build the database, ask it questions, check it and publish what it says."""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

import duckdb
import pandas as pd

from planning_db import __version__
from planning_db.case import write_case
from planning_db.config import BuildConfig
from planning_db.database import build_database, open_database
from planning_db.docs import outdated, write_docs
from planning_db.explorer import build_explorer
from planning_db.export import FORMATS, SIBLINGS, export_for, export_tables
from planning_db.findings import find
from planning_db.language import LANGUAGES
from planning_db.library import AREAS, find_question, load_questions, run_checks
from planning_db.tables import text_table

DEFAULT_DATABASE = Path("output/planning.duckdb")
ICONS = {"ok": "ok     ", "warning": "WARNING", "error": "ERROR  "}


def _build(args: argparse.Namespace) -> int:
    report = build_database(args.db, BuildConfig(scale=args.scale, seed=args.seed))
    size = args.db.stat().st_size / 1e6
    print(f"{args.db}: {report.total_rows:,} rows, {size:.1f} MB, built in {report.seconds:.0f} s")
    return 0


def _print_checks(con: duckdb.DuckDBPyConnection, lang: str) -> int:
    results = run_checks(con)
    for result in results:
        found = "" if result.status == "ok" else f"  ({result.failures:,} rows)"
        print(f"{ICONS[result.status]} {result.check.number:>2}. {result.check.title[lang]}{found}")
        if result.status == "error":
            print(text_table(result.examples))
    errors = sum(result.status == "error" for result in results)
    warnings = sum(result.status == "warning" for result in results)
    print(f"\n{len(results)} checks, {errors} errors, {warnings} warnings")
    return 1 if errors else 0


def _check(args: argparse.Namespace) -> int:
    with open_database(args.db) as con:
        return _print_checks(con, args.lang)


def _questions(args: argparse.Namespace) -> int:
    for area in AREAS:
        if args.area and area.lower() != args.area.lower():
            continue
        print(f"\n{area if args.lang == 'en' else AREAS[area]}")
        for question in (q for q in load_questions() if q.area == area):
            print(f"  {question.number:>2}  {question.title[args.lang]}")
    return 0


def _ask(args: argparse.Namespace) -> int:
    question = find_question(args.question)
    if args.sql:
        print(question.sql)
        return 0
    with open_database(args.db) as con:
        answer = con.execute(question.sql).df()
    if args.csv:
        args.csv.parent.mkdir(parents=True, exist_ok=True)
        answer.to_csv(args.csv, index=False)
        print(f"{args.csv}: {len(answer):,} rows")
        return 0
    print(f"{question.number}. {question.title[args.lang]}\n{question.why[args.lang]}\n")
    print(text_table(answer, args.lang))
    return 0


def _print_findings(con: duckdb.DuckDBPyConnection, lang: str) -> None:
    for finding in find(con):
        print(f"{finding.headline[lang]:>16}  [{finding.question:>2}] {finding.text[lang]}")


def _findings(args: argparse.Namespace) -> int:
    with open_database(args.db) as con:
        _print_findings(con, args.lang)
    return 0


def _print_paths(paths: Sequence[Path]) -> None:
    for path in paths:
        print(f"{path}  {path.stat().st_size / 1e3:,.0f} KB")


def _export(args: argparse.Namespace) -> int:
    with open_database(args.db) as con:
        if args.target in FORMATS:
            paths = export_tables(con, args.out, args.target, args.rows)
        else:
            paths = export_for(con, args.target, args.out)
    _print_paths(paths)
    return 0


def _case(args: argparse.Namespace) -> int:
    with open_database(args.db) as con:
        _print_paths(write_case(con, args.out, args.lang))
    return 0


def _site(args: argparse.Namespace) -> int:
    with open_database(args.db) as con:
        paths = build_explorer(con, args.out)
    size = sum(path.stat().st_size for path in paths) / 1e6
    print(f"{args.out}: {len(paths)} files, {size:.1f} MB")
    print(f"See it with: python -m http.server --directory {args.out}")
    return 0


def _docs(args: argparse.Namespace) -> int:
    with open_database(args.db) as con:
        if not args.check:
            _print_paths(write_docs(con, args.root))
            return 0
        old = outdated(con, args.root)
    for path in old:
        print(f"Out of date: {path}")
    print("Run `planning-db docs` and commit the result" if old else "Documentation is up to date")
    return 1 if old else 0


def _demo(args: argparse.Namespace) -> int:
    path = args.out / "planning.duckdb"
    report = build_database(path, BuildConfig(scale=args.scale))
    print(f"1. Database: {path}, {report.total_rows:,} rows in {report.seconds:.0f} s\n\n2. Checks")
    with open_database(path) as con:
        status = _print_checks(con, args.lang)
        print("\n3. What the data says")
        _print_findings(con, args.lang)
        print("\n4. The case: budget, staffing plan and memo")
        _print_paths(write_case(con, args.out / "case", args.lang))
        print("\n5. Web explorer")
        build_explorer(con, args.out / "site")
    print(f"python -m http.server --directory {args.out / 'site'}")
    return status


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="planning-db", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("-v", "--verbose", action="store_true", help="show the progress")
    commands = parser.add_subparsers(dest="command", required=True)

    def add(
        name: str, run: Callable[[argparse.Namespace], int], text: str, *needs: str
    ) -> argparse.ArgumentParser:
        command = commands.add_parser(name, help=text, description=text)
        command.set_defaults(run=run)
        if "db" in needs:
            command.add_argument("--db", type=Path, default=DEFAULT_DATABASE, help="database file")
        if "lang" in needs:
            command.add_argument("--lang", choices=LANGUAGES, default="en", help="language")
        return command

    build = add("build", _build, "generate the data and write the DuckDB file", "db")
    build.add_argument("--scale", type=float, default=1.0, help="1.0 = about 1.1 million rows")
    build.add_argument("--seed", type=int, default=42, help="same seed and scale, same database")

    add("check", _check, "run the data checks (exit code 1 when one fails)", "db", "lang")
    questions = add("questions", _questions, "list the business questions", "lang")
    questions.add_argument("--area", help=f"one of {', '.join(AREAS)}")

    ask = add("ask", _ask, "answer a question by its number or name", "db", "lang")
    ask.add_argument("question", help="for example 13 or budget_2027")
    ask.add_argument("--sql", action="store_true", help="print the query instead of the answer")
    ask.add_argument("--csv", type=Path, help="write the answer to a CSV file")

    add("findings", _findings, "print what the data says, in words", "db", "lang")

    export = add("export", _export, "write the data for another tool", "db")
    export.add_argument("target", choices=[*FORMATS, *SIBLINGS], help="format or sibling project")
    export.add_argument("--out", type=Path, required=True, help="target folder")
    export.add_argument("--rows", type=int, help="only the first rows of each table")

    case = add("case", _case, "write the budget workbook, the memo and its figures", "db", "lang")
    case.add_argument("--out", type=Path, default=Path("output/case"), help="target folder")

    site = add("site", _site, "build the web explorer", "db")
    site.add_argument("--out", type=Path, default=Path("output/site"), help="target folder")

    docs = add("docs", _docs, "write the documentation that depends on the data", "db")
    docs.add_argument("--root", type=Path, default=Path(), help="root of the repository")
    docs.add_argument("--check", action="store_true", help="only say what is out of date")

    demo = add("demo", _demo, "everything above in one folder, with a small database", "lang")
    demo.add_argument("--out", type=Path, default=Path("output/demo"), help="target folder")
    demo.add_argument("--scale", type=float, default=0.2, help="size of the network")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the command line and return its exit code."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(
                encoding="utf-8"
            )  # the Windows console defaults to a legacy code page
    pd.set_option("display.width", 200)
    args = _parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING, format="%(message)s"
    )
    try:
        return args.run(args)
    except (FileNotFoundError, KeyError, ValueError) as error:
        print(f"error: {error.args[0] if error.args else error}", file=sys.stderr)
        return 2
