# Contributing

Thanks for your interest! This repository is part of a personal portfolio, but issues and pull requests are welcome.

## Development setup

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
pre-commit install          # optional: runs ruff on every commit
```

## Everyday commands

| Task | Command |
|---|---|
| Lint | `ruff check .` |
| Format | `ruff format .` |
| Tests | `pytest` (a few minutes: it builds two databases) |
| Coverage | `pytest --cov --cov-report=term-missing` |
| Build the database | `planning-db build` |

A `Makefile` wraps the same commands (`make lint`, `make test`, `make docs`...).

## Ground rules

1. **Invented data only.** Never commit real records, names, IDs or file paths from any organization.
2. **A business rule lives in one view.** If two queries need it, it belongs in `sql/marts`.
3. **Every rule has a test.** If a rule changes a number, the PR says which number and why.
4. **The questions do not know the truth.** Only the generator and `recovery.py` read `truth.toml`.
5. **Keep commits small** and use [Conventional Commits](https://www.conventionalcommits.org/)
   (`feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `perf:`, `chore:`).
6. Update `CHANGELOG.md` under *Unreleased*.

## Add a question

Create `src/planning_db/sql/questions/27_short_name.sql`. The header is all that the command line,
the documentation and the explorer need:

```sql
/*
area: Money
title_en: The question, as a manager would ask it
title_es: La pregunta, como la haría un gerente
why_en: Why the answer matters.
why_es: Por qué importa la respuesta.
shows: the SQL technique
chart: stacked x=year y=revenue_usd color=study_code
*/
SELECT ...
ORDER BY ...;
```

- The charts are `line`, `stacked`, `grouped`, `hbar`, `heatmap`, `waterfall` and `none`.
- The names of the columns decide their format: `_usd`, `_pct` and `_month`.
- The last `ORDER BY` must leave no ties, so the answer is always the same.

A data check works the same way, in `sql/checks`, with a `severity` (`error` or `warning`). Add the way
to break it to `tests/test_checks.py`.

## Regenerating the generated files

| What | Command |
|---|---|
| Data dictionary, question book, memo, figures and the tables of the READMEs | `planning-db docs` |
| Sample data (`data/sample/`) | `planning-db export csv --rows 12 --out data/sample` |
| Notebook outputs | `pip install -e ".[notebook]"` then `jupyter nbconvert --to notebook --execute --inplace notebooks/*.ipynb` |
| Fingerprints of the data, after a change of the generator | `python tests/fingerprint.py` |
| Public holidays | `pip install -e ".[holidays]"` then `python scripts/update_holidays.py` |
| Screenshots of the explorer (`docs/img/explorer*.png`) | `planning-db site`, open question 14 in a window of 1280 × 860 and capture it in each language |

Everything is deterministic (seed 42), so a run on unchanged code produces no diff. CI fails when the
documentation and the database disagree.

## Releasing

1. Change the version in `pyproject.toml` and `src/planning_db/__init__.py`, and close *Unreleased* in
   `CHANGELOG.md`.
2. Push a tag with the same version (`v1.1.0`). The *Release* workflow builds the database, checks it
   and publishes the files.
