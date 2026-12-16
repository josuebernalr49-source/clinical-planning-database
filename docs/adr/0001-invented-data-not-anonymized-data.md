# ADR 0001 — Invented data, not anonymized data

- Status: accepted
- Date: 2026-12-15

## Context

A portfolio about planning needs data of a believable size and with believable problems. The quick way
is to take a real extract and change the names.

That does not protect anyone. A visit calendar with its dates, its volumes and its prices identifies a
study even when the study is called *A*. A few dates are enough to identify a person. And data of a
former employer is not mine to publish, whatever its names are.

## Decision

Generate everything. The only inputs are CSV files written by hand for a fictional network and public
holidays. No value was taken, scaled or estimated from a real record.

## Consequences

- The database can be published, changed and broken without asking anyone.
- The truth behind the data is known, so the analysis can be graded ([ADR 0003](0003-the-truth-stays-out-of-the-database.md)).
- The figures prove a way of working, not a result of a real company. The README says so.
- The generator is the largest part of the Python code, and its simplifications are written in
  [How the data is made](../how-the-data-is-made.md).
