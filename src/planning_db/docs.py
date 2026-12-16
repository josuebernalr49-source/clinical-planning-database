"""Write the documentation that depends on the data, and prove that it is up to date.

The data dictionary, the question book, the data-quality report, the memo and some blocks of the
READMEs are generated from the database. ``--check`` compares them with a fresh build, so continuous
integration fails when a number in the documentation is no longer true.
"""

from __future__ import annotations

import re
from pathlib import Path

import duckdb
import pandas as pd

from planning_db.case import MEMO_FILES, memo
from planning_db.catalog import Relation, foreign_keys, read_catalog
from planning_db.database import scalar
from planning_db.figures import save_figures
from planning_db.findings import Finding, find
from planning_db.language import LANGUAGES, number, read_template, write
from planning_db.library import (
    AREAS,
    Question,
    ask,
    find_question,
    load_checks,
    load_questions,
    run_checks,
)
from planning_db.recovery import Clue, recover
from planning_db.tables import markdown_table

READMES: dict[str, str] = {"en": "README.md", "es": "README.es.md"}
ANSWER_ROWS = 8
GENERATED = "<!-- Written by `planning-db docs`. Do not edit it by hand. -->"
STATUS_MARKS: dict[str, str] = {"ok": "✅", "warning": "⚠️", "error": "❌"}
_BLOCK = r"(<!-- {name} -->\n).*?(<!-- /{name} -->)"


def _anchor(heading: str) -> str:
    """The anchor that GitHub gives to a heading."""
    return re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")


def _heading(question: Question) -> str:
    return f"{question.number}. {question.title['en']}"


def _link(question: Question, text: str) -> str:
    return f"[{text}](docs/questions.md#{_anchor(_heading(question))})"


def _escape(text: str) -> str:
    return text.replace("|", "\\|")


def _page(title: str, *paragraphs: str) -> str:
    return "\n\n".join([f"# {title}", GENERATED, *paragraphs]) + "\n"


def _diagram(con: duckdb.DuckDBPyConnection, relations: list[Relation]) -> str:
    """Entity-relationship diagram in Mermaid, with the keys of each table."""
    lines = ["```mermaid", "erDiagram"]
    lines += [
        f"    {key.parent} ||--o{{ {key.table} : {key.columns[-1]}"
        for key in foreign_keys(con)
        if key.parent != key.table
    ]
    for relation in relations:
        keys = [column for column in relation.columns if column.is_key or column.references]
        if relation.is_view or not keys:
            continue
        lines.append(f"    {relation.name} {{")
        for column in keys:
            role = "PK" if column.is_key else "FK"
            lines.append(f"        {column.kind} {column.name} {role}")
        lines.append("    }")
    return "\n".join([*lines, "```"])


def _column_table(relation: Relation) -> str:
    lines = ["| Column | Type | Key | Meaning |", "|---|---|---|---|"]
    for column in relation.columns:
        key = ["PK"] if column.is_key else []
        if column.references:
            key.append(f"[{column.references}](#{_anchor(column.references)})")
        cells = (f"`{column.name}`", column.kind, ", ".join(key), _escape(column.description))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def data_dictionary(con: duckdb.DuckDBPyConnection) -> str:
    """Every table and view, with the meaning of each column."""
    text, relations = read_template("docs.toml")["dictionary"], read_catalog(con)
    parts = [text["intro"], "## Diagram", _diagram(con, relations), text["self_references"]]
    for domain in dict.fromkeys(relation.domain for relation in relations):
        parts.append(f"## {domain}")
        for relation in (r for r in relations if r.domain == domain):
            size = f"**{number(relation.rows)} row{'' if relation.rows == 1 else 's'}.**"
            parts += [
                f"### {relation.name}",
                f"{relation.description}. {size}",
                _column_table(relation),
            ]
    return _page("Data dictionary", *parts)


def question_book(con: duckdb.DuckDBPyConnection) -> str:
    """Every business question with its query and the first rows of the answer."""
    parts = [read_template("docs.toml")["questions"]["intro"]]
    for area in AREAS:
        parts.append(f"## {area}")
        for question in (q for q in load_questions() if q.area == area):
            answer = ask(con, question.slug)
            parts += [
                f"### {_heading(question)}",
                f"*{question.title['es']}*",
                question.why["en"],
                f"**SQL:** {question.shows}",
                f"```sql\n{question.sql.strip()}\n```",
                markdown_table(answer.head(ANSWER_ROWS)),
            ]
            if len(answer) > ANSWER_ROWS:
                parts.append(f"*First {ANSWER_ROWS} of {number(len(answer))} rows.*")
    return _page("Question book", *parts)


def quality_report(con: duckdb.DuckDBPyConnection) -> str:
    """Every data check and what it found."""
    text = read_template("docs.toml")["quality"]
    rows = []
    for result in run_checks(con):
        check = result.check
        path = f"../src/planning_db/sql/checks/{check.number:02d}_{check.slug}.sql"
        rows.append(
            {
                "Check": f"[{check.number}]({path})",
                "Rule": _escape(check.title["en"]),
                "Severity": check.severity,
                "Rows that break it": result.failures,
                "Result": STATUS_MARKS[result.status],
            }
        )
    return _page("Data quality", text["intro"], markdown_table(pd.DataFrame(rows)), text["outro"])


def _size(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    relations = read_catalog(con)
    rows = {relation.name: relation.rows for relation in relations if not relation.is_view}
    return {
        "rows": sum(rows.values()),
        "tables": len(rows),
        "views": len(relations) - len(rows),
        "people": rows["subject"],
        "subjects": scalar(con, "SELECT count(*) FROM mart.subject_timeline"),
        "appointments": rows["appointment"],
        "plan": rows["plan_activity"],
        "questions": len(load_questions()),
        "checks": len(load_checks()),
    }


def _findings_block(findings: list[Finding], lang: str) -> str:
    lines = [read_template("docs.toml")["findings"][lang], "|---|---|:---:|"]
    for finding in findings:
        link = _link(find_question(finding.slug), str(finding.question))
        lines.append(f"| **{finding.headline[lang]}** | {_escape(finding.text[lang])} | {link} |")
    return "\n".join(lines)


def _truth_block(clues: list[Clue], lang: str) -> str:
    lines = [read_template("docs.toml")["truth"][lang], "|---|---|---|:---:|"]
    for clue in clues:
        name, planted, found = clue.describe(lang)
        link = _link(find_question(clue.source), str(clue.question))
        lines.append(f"| {name} | {planted} | {found} | {link} |")
    return "\n".join(lines)


def _questions_block(lang: str) -> str:
    parts = []
    for area, translated in AREAS.items():
        questions = [question for question in load_questions() if question.area == area]
        lines = [f"- {_link(q, f'{q.number}. {q.title[lang]}')}" for q in questions]
        parts += [f"**{area if lang == 'en' else translated}**", "\n".join(lines)]
    return "\n\n".join(parts)


def fill_blocks(text: str, blocks: dict[str, str]) -> str:
    """Replace what is between ``<!-- name -->`` and ``<!-- /name -->``.

    Raises:
        ValueError: if the text has no such block.
    """
    for name, content in blocks.items():
        pattern = re.compile(_BLOCK.format(name=name), re.DOTALL)
        if not pattern.search(text):
            raise ValueError(f"Block <!-- {name} --> not found")
        text = pattern.sub(lambda match, body=content: f"{match[1]}{body}\n{match[2]}", text)
    return text


def build_docs(con: duckdb.DuckDBPyConnection, root: str | Path) -> dict[Path, str]:
    """The text of every generated file, by path."""
    base = Path(root)
    texts = {
        base / "docs" / "data-dictionary.md": data_dictionary(con),
        base / "docs" / "questions.md": question_book(con),
        base / "docs" / "data-quality.md": quality_report(con),
    }
    size, findings, clues = _size(con), find(con), recover(con)
    for lang in LANGUAGES:
        texts[base / "docs" / MEMO_FILES[lang]] = memo(con, lang)
        readme = base / READMES[lang]
        blocks = {
            "size": write(read_template("docs.toml")["size"][lang], size, lang),
            "findings": _findings_block(findings, lang),
            "truth": _truth_block(clues, lang),
            "questions": _questions_block(lang),
        }
        texts[readme] = fill_blocks(readme.read_text(encoding="utf-8"), blocks)
    return texts


def outdated(con: duckdb.DuckDBPyConnection, root: str | Path) -> list[Path]:
    """Generated files that no longer match the database."""
    return [
        path
        for path, text in build_docs(con, root).items()
        if not path.exists() or path.read_text(encoding="utf-8") != text
    ]


def write_docs(con: duckdb.DuckDBPyConnection, root: str | Path) -> list[Path]:
    """Write every generated file and the figures. Returns what was written."""
    texts = build_docs(con, root)
    for path, text in texts.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8", newline="\n")
    images = Path(root) / "docs" / "img"
    return [*texts, *(path for lang in LANGUAGES for path in save_figures(con, images, lang))]
