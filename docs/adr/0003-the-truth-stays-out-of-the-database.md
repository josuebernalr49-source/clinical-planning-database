# ADR 0003 — The hidden truth stays out of the database

- Status: accepted
- Date: 2026-12-15

## Context

The generator knows everything: how many people miss a visit, which study is late, which price is
missing. If that knowledge reached the database, the analysis would only be reading its own answer.

## Decision

The rates and the gaps live in `reference/truth.toml`. Only the generator and one module that grades the
answers (`recovery.py`) read it. The database has no table, column or comment that reveals it, and the
module that writes the findings never opens it.

## Consequences

- The questions have to work for their answer, as they would with real data.
- The README can show the true value next to the value that the SQL found, and a test fails if they
  separate.
- Whoever wants to practice can query the database first and open the file later.
