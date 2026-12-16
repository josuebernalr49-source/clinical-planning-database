# ADR 0004 — Plans follow the real pace, not the contract

- Status: accepted
- Date: 2026-12-15

## Context

Every plan up to 2026 assumed that a late study would still meet its contract on time. The subjects
that were missing moved to the months that were left, so each version needed a faster pace than the one
before, while the real pace did not change. The budget was late by design.

The alternatives were a correction factor agreed in a meeting, a statistical model of each study, or
the recent pace of the study itself.

## Decision

Open studies keep the average pace of their last six months, corrected by season, until they complete
their contract. Studies that have not started follow their contract with a delay and a share that
depend on the scenario. The method had to beat the old one in a backtest before it was used: the 2026
budget was made again with only the data of its day (question 23).

## Consequences

- The budget is lower than the sum of the contracts. The difference is visible and has a name.
- Anyone can check the number with a division. That matters more here than a small gain in accuracy.
- A study that gets better is recognized only after some months. A plan with a real reason to expect a
  change has to say it as an assumption, not hide it in the method.
- The end date of each study becomes a result, and shows which contracts have to be renegotiated
  (question 8).
