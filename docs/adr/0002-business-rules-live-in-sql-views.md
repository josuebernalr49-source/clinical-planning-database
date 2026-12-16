# ADR 0002 — Business rules live in SQL views, once

- Status: accepted
- Date: 2026-12-15

## Context

"Active subjects" can have four right answers, depending on whether adverse events count, which date is
the entry and what happens with the month in progress. When each report decides on its own, two reports
of the same day show two numbers, and the meeting is about the difference.

The rules could live in Python, in each report, or in the database.

## Decision

Each rule is written once, in a view of the `mart` schema. The questions, the workbook, the memo, the
explorer and the exports read the views and never repeat a rule. The tables keep the facts, with keys,
references and allowed values enforced by the engine.

Python generates the data and formats the results. It does not calculate a business number.

## Consequences

- Anyone who knows SQL can read, question and reuse a rule, from any tool that opens the file.
- A change of rule is a change of one file, and every report moves with it.
- The logic can run anywhere DuckDB runs, including a browser.
- SQL is harder to test in small pieces than Python. The data checks, the comparison with the Python
  code of the sibling projects and the hidden truth cover that gap.
