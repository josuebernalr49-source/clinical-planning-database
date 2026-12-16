# How the data is made

Nothing here was copied, masked or sampled from a real system. A program invents a network and lets
it run, day by day, from January 2021 to December 15, 2026. Then it makes the plans that a planning
team would have published along the way.

## 1. The network

The starting point is a set of small CSV files written by hand
([reference](../src/planning_db/reference)): five sites in five countries with their public holidays,
twelve studies and one sub-study with their protocols, five sponsors, eight jobs and the contracts
that say how many subjects each site must enroll and by when.

A separate file, [truth.toml](../src/planning_db/reference/truth.toml), holds what nobody in the
network knows: how often people miss a visit at each site, how fast each study really enrolls, how
much salaries will grow, which activity nobody priced. **It is never loaded into the database.**

## 2. The people

Each study enrolls at its real pace, with a slow start, a season (December is weak) and chance. For
each person who enters, the generator also creates those who were called and said no, and those who
failed the screening.

A person follows the calendar of their protocol. On the way they can:

- miss a visit (more often on Mondays, and more at some sites) and get a second date, or not,
- leave the study, with or without a closing visit,
- have an adverse event or an unscheduled visit,
- continue into an extension, or join a sub-study,
- be a mother whose infant is the real subject of the study.

Visits only happen on days when the site is open. Each one leaves a form that somebody types in days
later, and sometimes never.

Some records are wrong on purpose, as in any real system: a finished study whose subjects still show
as *Enrolled*, last visits that were never recorded, a study without its entry milestone.

## 3. The plans

A plan is the expected number of activities per month. The generator combines how many subjects will
enter each month with how many of them will reach each visit of the calendar.

Every version uses **only what was known on the day it was published**: the real enrollment up to the
month before, and an assumption for the rest.

| Versions | Assumption |
|---|---|
| Budgets 2025 and 2026, and the three reforecasts of 2026 | Every study catches up and meets its contract on time |
| Budget 2027 | Open studies keep the pace of their last six months |
| Backtest of 2026 | The 2027 method with the data of November 2025 |

The scenarios change the pace, the drop-out, the start dates and the size of the studies that have
not begun.

## 4. Money and people

Prices, supplies and salaries have a validity date and grow at different rates, so the margin of the
same visit changes with the years. Each activity takes some minutes of each job.

The staff reacts late, as it does in real life: every quarter the network looks at the work of the
last six months and adjusts its teams. When the work falls, people remain; when a site opens, they
are missing.

## 5. Same seed, same database

Every random number comes from a stream that depends on the seed, the study and the site. The same
seed and scale always build the same rows, and changing one study does not move the others.
`--scale` changes the size of the network and keeps its ratios.

Prices and planned quantities are
[rounded in two steps](../src/planning_db/rounding.py). The last bit of a calculation can change with
the processor, and it must not decide whether 7.875 becomes 7.87 or 7.88.

## What it leaves out

- **Cash.** There are no invoices, collections or payment delays.
- **Indirect costs**, taxes and exchange rates. All the money is in US dollars.
- **Absences** of the staff, training and turnover.
- **Coincidences between sites.** A bad month at one site does not make another one worse.
- **Behavior that depends on the plan.** In real life people react to a target; here they do not.

The results are useful to show a way of working. They say nothing about any real network.
