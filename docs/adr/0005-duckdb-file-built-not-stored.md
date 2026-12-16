# ADR 0005 — One DuckDB file, built in CI and not stored in git

- Status: accepted
- Date: 2026-12-15

## Context

The database has about a million rows. The reader should be able to open it in a minute, and the
project should not need a server that someone has to pay for and keep alive.

A server such as PostgreSQL asks every reader to install and load it. SQLite has no real types or
analytic functions of the same level. A large file inside git makes every clone slow, forever.

## Decision

- **DuckDB, one file.** It has constraints, comments, window functions and Parquet, and it runs inside
  Python, a desktop client or a browser.
- **Old file format on purpose** (`v1.2.0`), so clients that are not up to date can open it.
- **Nothing large in git.** The repository holds the generator and a small sample. CI builds the
  database for the web explorer, and each release carries the DuckDB file, the Parquet files and the
  workbooks.
- **An explorer without a server.** The page loads Parquet files and runs the questions with
  DuckDB-Wasm in the reader's own computer.

## Consequences

- The published data is always the one that the code of that version builds.
- The explorer costs nothing and cannot go down with a server.
- The first query in the browser waits for the engine to download. The stored answers are on screen
  before that.
- DuckDB allows a single writer. It is enough to publish data, not to run an operation on it.
