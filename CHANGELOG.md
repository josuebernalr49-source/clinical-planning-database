# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.0.0] - 2026-12-16

### Added
- Generator of a fictional clinical research network: five sites, twelve studies and one sub-study,
  29,070 people and 1,018,079 appointments from January 2021 to December 15, 2026, followed day by
  day through their protocols. Deterministic (seed 42), with a configurable size.
- Seven published plans with three scenarios each, made only with what was known on their day: two
  budgets and three reforecasts at the contract pace, a backtest, and the 2027 budget with a
  five-year plan at the real pace.
- DuckDB database of 22 tables with primary keys, foreign keys, allowed values and a comment on every
  column. Money and quantities are exact decimals.
- Nine views with the business rules: executed work, entry and exit of each subject, monthly balance,
  value of the work, income statement, people needed and available, and plan accuracy.
- 26 business questions in SQL, with their title and reason in English and Spanish, and 18 data
  checks.
- The hidden truth of the simulation in a file outside the database, and 12 clues that the SQL has to
  recover from the data.
- Findings in words, decision memo, figures and an Excel budget with live formulas and a scenario
  selector, in English and Spanish.
- Web explorer without a server: the stored answers, the SQL and the complete database running in the
  browser with DuckDB-Wasm.
- Documentation written from the database and compared with it in continuous integration.
- Exports to Parquet, CSV and the input folders of `enrollment-scenario-forecast` and
  `workforce-capacity-planner`, with a script that compares both projects with the views row by row.
- `planning-db` CLI: `build`, `check`, `questions`, `ask`, `findings`, `export`, `case`, `site`,
  `docs`, `demo`.
