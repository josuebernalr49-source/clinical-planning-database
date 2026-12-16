# Clinical Planning Database

**English** · [Español](README.es.md)

The complete database of a clinical research network (operations, plans, prices, salaries and
staff) and the SQL that turns it into a budget and a hiring plan. Every row is invented.

[![CI](https://github.com/josuebernalr49-source/clinical-planning-database/actions/workflows/ci.yml/badge.svg)](https://github.com/josuebernalr49-source/clinical-planning-database/actions/workflows/ci.yml)
[![Explorer](https://github.com/josuebernalr49-source/clinical-planning-database/actions/workflows/pages.yml/badge.svg)](https://josuebernalr49-source.github.io/clinical-planning-database/)
![Python 3.11 | 3.12 | 3.13 | 3.14](https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13%20%7C%203.14-blue)
![DuckDB](https://img.shields.io/badge/SQL-DuckDB-FFF000?logo=duckdb&logoColor=black)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

| Start here | |
|---|---|
| 🔎 **[Open the database in your browser](https://josuebernalr49-source.github.io/clinical-planning-database/)** | Read the answers, change the SQL and run it. Nothing to install. |
| 📝 **[Read the 2027 budget memo](docs/budget-2027.md)** | What the numbers mean and what management is asked to approve. |
| ⬇️ **[Download the data and the Excel budget](https://github.com/josuebernalr49-source/clinical-planning-database/releases/latest)** | DuckDB file, Parquet files and a workbook with a scenario selector. |

[![The web explorer: a question, its chart and its SQL](docs/img/explorer.png)](https://josuebernalr49-source.github.io/clinical-planning-database/)

> **Context.** I built this from scratch after working on the business planning team of a multi-site
> clinical research network (2026). The questions are the kind a planning team answers every month.
> The network, its studies, people, prices and salaries are fictional and come from the generator in
> this repository. No company code or data was used.

## The business problem

A planning team gets the same questions every month. Are we on budget? If not, why? How many people
are in each study? Who do we hire? What will next year bring? The answers live in four places that do
not talk to each other:

- **The activity log**: what was booked, what happened and what was typed in, visit by visit.
- **The plans**: a budget a year and a reforecast every quarter, each one with three scenarios.
- **The contracts**: how many subjects each study needs, by when and at what price.
- **The payroll**: who is available at each site and what they cost.

"How much will 2027 bring, and who do we need?" crosses the four. This project puts them in one
database where every number has a single definition, and answers with SQL that anyone can read.

## What is inside

<!-- size -->
**1,099,756 rows** in 22 tables and 9 views: 29,070 people contacted, 20,067 subjects in a study, 1,018,079 appointments and 26,206 plan rows. 26 business questions and 18 data checks, all in SQL.
<!-- /size -->

| Piece | What it gives you |
|---|---|
| [Database](docs/data-dictionary.md) | Tables with enforced keys, and views where each business rule is written once |
| [Question book](docs/questions.md) | One SQL file per business question, with the technique it shows and its answer |
| [Data checks](docs/data-quality.md) | Queries that return the rows that break a rule |
| [Notebook](notebooks/01_from_the_log_to_the_decision.ipynb) | The whole path in twelve steps, from the visits of one person to the decisions |
| [Web explorer](https://josuebernalr49-source.github.io/clinical-planning-database/) | The same database running inside the browser, in English and Spanish |
| [Excel budget](https://github.com/josuebernalr49-source/clinical-planning-database/releases/latest) | Live formulas over the data: change the scenario and everything follows |
| [Decision memo](docs/budget-2027.md) | Two pages for management, written from the answers |
| `planning-db` | One command that builds all of the above |

## What the data says

<!-- findings -->
| Number | What it means | Query |
|---|---|:---:|
| **-17.7%** | Up to November 2026, revenue is $1.9M below the budget. 90% of the gap is work that did not happen, not prices; LUMEN-118 alone explains 49% of the missing activities. | [14](docs/questions.md#14-why-did-2026-revenue-miss-the-budget-volume-mix-or-price) |
| **19.4% → 5.5%** | The 2026 budget assumed that every study would catch up, and missed by 19.4%. Made again with the real pace and only the data of that day, it misses by 5.5%. That is why the 2027 budget changed its method. | [23](docs/questions.md#23-would-the-new-planning-method-have-worked-last-year) |
| **$8.0M** | The 2027 budget is $8.0M of revenue, with a range from $6.4M to $8.6M. It is 24% less than 2025, and 28% of it depends on studies that have not started. | [13](docs/questions.md#13-what-does-the-2027-budget-look-like-in-each-scenario) |
| **46%** | 46% of the distance between the pessimistic and the optimistic 2027 comes from one study, FJORD-220, which has not started yet. Its start date deserves a weekly follow-up. | [25](docs/questions.md#25-what-makes-the-difference-between-the-pessimistic-and-the-optimistic-2027) |
| **-33%** | With the studies of today, 2028 brings 33% less revenue than 2026, and 2029 72% less. Keeping the size of 2026 takes $3.1M of new work for 2028 and $6.6M for 2029. | [26](docs/questions.md#26-how-long-does-the-work-we-already-have-last) |
| **5 of 5** | At the pace of the last six months, 5 of 5 open contracts miss their enrollment date. The worst is LUMEN-118 / ALB, 10 months late. | [8](docs/questions.md#8-which-studies-will-miss-their-enrollment-deadline-and-by-how-much) |
| **53.6% → 50.4%** | The same basket of work left 53.6% of margin in 2024 and will leave 50.4% in 2027: prices grow 3% a year, supplies 5% and salaries 6%. | [15](docs/questions.md#15-does-the-same-work-still-leave-the-same-margin) |
| **6.0 → 3.0 FTE** | The growing sites are short of 6.0 full-time people in 2027 while ALB has 20.7 free. Data entry and calls can be done from ALB, so the plan only hires 3.0 ($66k in the year). | [18](docs/questions.md#18-who-do-we-have-to-hire-in-2027-where-and-from-which-month) |
| **$1.1M** | If nobody acts, $1.1M of the 2027 payroll (43%) pays hours with no work behind them, and $644k of it is at ALB. Not replacing the people who leave there is the first decision to take. | [19](docs/questions.md#19-how-much-do-the-hours-nobody-uses-cost-us) |
| **$141k** | 569 executed visits have no price: about $141k that nobody invoiced. Another 1,107 have no time standard: 3,482 hours that no staffing plan can see. | [16](docs/questions.md#16-what-work-did-we-do-that-nobody-priced-or-timed) |
| **5.9%** | GLACIER-150 was cancelled in October and stayed in the optimistic plan. Left there, it would overstate 2027 by $505k (5.9%). | [24](docs/questions.md#24-what-happens-if-nobody-removes-a-cancelled-study-from-the-plan) |
| **14.9%** | At BRS, 14.9% of the follow-up visits booked on a Monday are missed; the network average is 7.2%. A call on Friday is the first thing to try. | [3](docs/questions.md#3-on-which-days-and-at-which-sites-do-people-miss-their-visits) |
| **7 days** | CMB needs 7 days to type in a visit; ALB needs 2. 292 forms are more than 30 days old. | [5](docs/questions.md#5-how-long-does-data-entry-take-and-how-many-forms-are-pending) |
<!-- /findings -->

![Revenue by year: executed, planned in running studies and planned in studies that have not started](docs/img/order_book.png)

![People missing and people free by site and month of 2027](docs/img/capacity_2027.png)

## Can the answers be trusted?

Real data never tells you whether an analysis was right. Invented data does. The generator follows
rates and gaps that are **not stored in the database**, and the SQL has to find them:

<!-- truth -->
| Hidden in the simulation | True value | Found by the SQL | Query |
|---|---|---|:---:|
| Visits missed at BRS, compared with ALB | 2.1× | 2.0× | [3](docs/questions.md#3-on-which-days-and-at-which-sites-do-people-miss-their-visits) |
| Visits missed on Mondays, compared with Tuesday to Thursday | 1.7× | 1.8× | [3](docs/questions.md#3-on-which-days-and-at-which-sites-do-people-miss-their-visits) |
| Adults 18-64 who leave ATLAS-301 each month | 1.7% | 1.7% | [9](docs/questions.md#9-how-long-do-subjects-stay-younger-against-older-adults-in-atlas-301) |
| Adults 65+ who leave ATLAS-301 each month | 0.6% | 0.6% | [9](docs/questions.md#9-how-long-do-subjects-stay-younger-against-older-adults-in-atlas-301) |
| People who fail the screening of LUMEN-118 | 24% | 24% | [10](docs/questions.md#10-how-many-people-do-we-call-to-enroll-one-subject) |
| Real enrollment of LUMEN-118, as a share of its contract | 74% | 73% | [22](docs/questions.md#22-which-studies-keep-promising-to-catch-up) |
| Site that takes longest to type in its forms | CMB | CMB | [5](docs/questions.md#5-how-long-does-data-entry-take-and-how-many-forms-are-pending) |
| Yearly growth of prices | 3.0% | 3.0% | [15](docs/questions.md#15-does-the-same-work-still-leave-the-same-margin) |
| Yearly growth of supplies and stipends | 5.0% | 5.0% | [15](docs/questions.md#15-does-the-same-work-still-leave-the-same-margin) |
| Yearly growth of salaries | 6.0% | 6.0% | [15](docs/questions.md#15-does-the-same-work-still-leave-the-same-margin) |
| Activities that nobody priced | CORAL-205: Unscheduled Visit, LUMEN-118 Substudy: Substudy Visit B | CORAL-205: Unscheduled Visit, LUMEN-118 Substudy: Substudy Visit B | [16](docs/questions.md#16-what-work-did-we-do-that-nobody-priced-or-timed) |
| Activities that nobody timed | HARBOR-330: Extension Month 6 | HARBOR-330: Extension Month 6 | [16](docs/questions.md#16-what-work-did-we-do-that-nobody-priced-or-timed) |
<!-- /truth -->

The same numbers are also checked from other sides:

- **Two implementations.** The entry and exit of every subject and the staffing need of every month
  match, row by row, the Python code of two other projects:
  [enrollment-scenario-forecast](https://github.com/josuebernalr49-source/enrollment-scenario-forecast)
  and [workforce-capacity-planner](https://github.com/josuebernalr49-source/workforce-capacity-planner)
  ([script](scripts/cross_check.py)).
- **Two engines.** The explorer can run every question again inside your browser and compare the
  results with the stored ones: open *Checks* and press *Run everything in my browser*.
- **The database refuses bad rows.** Keys, references and allowed values are constraints, not hopes.
- **The documentation cannot lie.** The numbers on this page are written from the database, and CI
  fails when one of them is no longer true.

## How it fits together

```mermaid
flowchart LR
    TRUTH["Hidden truth<br/>rates and gaps"] -.-> GEN
    REF["Reference data<br/>sites · studies · protocols"] --> GEN[Generator]
    GEN --> DB[("Tables<br/>keys and checks")]
    DB --> MART["Views<br/>business rules"]
    MART --> Q["Questions<br/>SQL"]
    MART --> C["Data checks<br/>SQL"]
    Q --> WEB[Web explorer]
    Q --> MEMO[Decision memo]
    MART --> XL[Excel budget]
    DB --> OUT[Parquet · CSV]
    Q -. "compare" .-> TRUTH
```

The generator follows each person through their protocol, day by day: calls, visits, missed
appointments, second dates, withdrawals, forms typed in late. Each plan is then made with only what
was known on the day it was published. [How the data is made](docs/how-the-data-is-made.md) explains
it and says what it leaves out.

## Quickstart

```bash
git clone https://github.com/josuebernalr49-source/clinical-planning-database.git
cd clinical-planning-database
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -e .

planning-db build                 # output/planning.duckdb, in less than a minute
planning-db findings              # what the data says, in words
planning-db questions             # the list of business questions
planning-db ask 13                # answer one of them (--sql shows the query, --csv saves it)
planning-db check                 # run the data checks
planning-db case --out output/case   # Excel budget, memo and figures (--lang es for Spanish)
planning-db site --out output/site   # the web explorer

planning-db demo                  # everything, with a smaller network
```

To use the data without installing anything, download it from the
[latest release](https://github.com/josuebernalr49-source/clinical-planning-database/releases/latest)
and open it with DBeaver, Power BI, the DuckDB command line or Python:

```python
import duckdb

con = duckdb.connect("planning.duckdb", read_only=True)
con.sql("""
    SELECT study_code, sum(revenue_usd) AS revenue, sum(margin_usd) AS margin
    FROM mart.pnl_month
    WHERE series = 'Conservative' AND year(month) = 2027
    GROUP BY study_code
    ORDER BY revenue DESC
""")
```

[data/sample](data/sample) has the first rows of every table as CSV, to look at them on GitHub.

## The questions

<!-- questions -->
**Operations**

- [1. How much work did each site execute every year?](docs/questions.md#1-how-much-work-did-each-site-execute-every-year)
- [2. How much of the 2026 budget did each study execute?](docs/questions.md#2-how-much-of-the-2026-budget-did-each-study-execute)
- [3. On which days and at which sites do people miss their visits?](docs/questions.md#3-on-which-days-and-at-which-sites-do-people-miss-their-visits)
- [4. How many visits happened inside the window the protocol allows?](docs/questions.md#4-how-many-visits-happened-inside-the-window-the-protocol-allows)
- [5. How long does data entry take, and how many forms are pending?](docs/questions.md#5-how-long-does-data-entry-take-and-how-many-forms-are-pending)

**Subjects**

- [6. How many subjects were active each month, and why did the number change?](docs/questions.md#6-how-many-subjects-were-active-each-month-and-why-did-the-number-change)
- [7. How many different subjects were active in each year?](docs/questions.md#7-how-many-different-subjects-were-active-in-each-year)
- [8. Which studies will miss their enrollment deadline, and by how much?](docs/questions.md#8-which-studies-will-miss-their-enrollment-deadline-and-by-how-much)
- [9. How long do subjects stay? Younger against older adults in ATLAS-301](docs/questions.md#9-how-long-do-subjects-stay-younger-against-older-adults-in-atlas-301)
- [10. How many people do we call to enroll one subject?](docs/questions.md#10-how-many-people-do-we-call-to-enroll-one-subject)

**Money**

- [11. Which studies make money? 2026 up to the last complete month](docs/questions.md#11-which-studies-make-money-2026-up-to-the-last-complete-month)
- [12. How much do we depend on our biggest sponsors?](docs/questions.md#12-how-much-do-we-depend-on-our-biggest-sponsors)
- [13. What does the 2027 budget look like in each scenario?](docs/questions.md#13-what-does-the-2027-budget-look-like-in-each-scenario)
- [14. Why did 2026 revenue miss the budget? Volume, mix or price](docs/questions.md#14-why-did-2026-revenue-miss-the-budget-volume-mix-or-price)
- [15. Does the same work still leave the same margin?](docs/questions.md#15-does-the-same-work-still-leave-the-same-margin)
- [16. What work did we do that nobody priced or timed?](docs/questions.md#16-what-work-did-we-do-that-nobody-priced-or-timed)

**Staffing**

- [17. Where will people be missing, and where will they be idle in 2027?](docs/questions.md#17-where-will-people-be-missing-and-where-will-they-be-idle-in-2027)
- [18. Who do we have to hire in 2027, where and from which month?](docs/questions.md#18-who-do-we-have-to-hire-in-2027-where-and-from-which-month)
- [19. How much do the hours nobody uses cost us?](docs/questions.md#19-how-much-do-the-hours-nobody-uses-cost-us)
- [20. Was it a weak month, or just a short one?](docs/questions.md#20-was-it-a-weak-month-or-just-a-short-one)

**Planning**

- [21. How good are our plans?](docs/questions.md#21-how-good-are-our-plans)
- [22. Which studies keep promising to catch up?](docs/questions.md#22-which-studies-keep-promising-to-catch-up)
- [23. Would the new planning method have worked last year?](docs/questions.md#23-would-the-new-planning-method-have-worked-last-year)
- [24. What happens if nobody removes a cancelled study from the plan?](docs/questions.md#24-what-happens-if-nobody-removes-a-cancelled-study-from-the-plan)
- [25. What makes the difference between the pessimistic and the optimistic 2027?](docs/questions.md#25-what-makes-the-difference-between-the-pessimistic-and-the-optimistic-2027)
- [26. How long does the work we already have last?](docs/questions.md#26-how-long-does-the-work-we-already-have-last)
<!-- /questions -->

## Key rules

| Term | Definition |
|---|---|
| Executed work | Appointments whose status is *CRF entered* or *Closed* (done, form still pending) |
| Cut-off | Last complete month. The month in progress is never compared with a full one |
| Subject | A person with executed work that proves they are in the study. Adverse events and data queries do not count, sub-studies share the subjects of their study, and in mother-infant studies the infant is the subject |
| Entry and exit | The protocol milestones. Without them, documented fallbacks for withdrawn, completed and finished studies |
| Balance | Opening + entries − exits = closing, for every site, study and month |
| Scenario | Pessimistic, Conservative (the budget) and Optimistic: three sets of assumptions, not a probability range |
| Plan in force | Open studies follow the real pace of their last six months, never the pace of the contract |
| FTE | Quantity × minutes ÷ 60 ÷ (business days × hours of the working day) |
| Contribution margin | Revenue − variable costs − cost of the hours that the work needs |
| Cancelled studies | They never reach the views |

## Project structure

```text
clinical-planning-database/
├── src/planning_db/
│   ├── reference/        # sites, studies, protocols, holidays (CSV) and truth.toml
│   ├── sql/
│   │   ├── schema/       # tables, keys, checks and comments
│   │   ├── marts/        # views with the business rules
│   │   ├── questions/    # one file per business question
│   │   ├── checks/       # one file per data rule
│   │   └── extracts/     # inputs for the reports and for the sibling projects
│   ├── subjects.py, appointments.py, planning.py, finance.py   # the generator
│   ├── database.py       # build: schema → data → constraints → views
│   ├── library.py        # reads the SQL files and runs them
│   ├── findings.py       # what the data says, in two languages
│   ├── recovery.py       # the hidden truth against the answers
│   ├── workbook.py, figures.py, case.py   # Excel budget, charts and memo
│   ├── web/, explorer.py # the web explorer (DuckDB-Wasm and Plotly, no server)
│   ├── docs.py           # writes the documentation and checks it
│   └── cli.py            # planning-db
├── docs/                 # memo, question book, data dictionary, ADRs
├── notebooks/            # from the raw log to the decision, step by step
├── data/sample/          # first rows of every table
├── scripts/              # cross-check with the sibling projects
└── tests/
```

## Testing and quality

- **Every check can fail.** A test breaks each rule on purpose and confirms that its query notices.
- **Every workbook formula is checked** against the database, in the three scenarios.
- **Reproducible.** The same seed builds the same database, row by row, on Windows and Linux.
- **CI** on Python 3.11 to 3.14, with the oldest and the newest packages allowed: lint, tests, the
  demo, and the documentation against a fresh build. The explorer is published from there, so the
  repository holds no large files.

```bash
pip install -e ".[dev]"
ruff check . && ruff format --check .
pytest --cov
```

## Design decisions

| ADR | Decision |
|---|---|
| [0001](docs/adr/0001-invented-data-not-anonymized-data.md) | Invented data, not anonymized data |
| [0002](docs/adr/0002-business-rules-live-in-sql-views.md) | Business rules live in SQL views, once |
| [0003](docs/adr/0003-the-truth-stays-out-of-the-database.md) | The hidden truth stays out of the database |
| [0004](docs/adr/0004-plans-follow-the-real-pace.md) | Plans follow the real pace, not the contract |
| [0005](docs/adr/0005-duckdb-file-built-not-stored.md) | One DuckDB file, built in CI and not stored in git |
| [0006](docs/adr/0006-documentation-written-from-the-data.md) | Documentation written from the data |

## Skills demonstrated

| Business Planning Partner responsibility | Where it shows in this repository |
|---|---|
| Own the annual budget | Three scenarios with backlog and pipeline, an Excel model with live formulas and a decision memo |
| Explain the gap with the budget | Price-volume-mix bridge, and the study behind half of the missing activities |
| Improve how plans are made | A backtest that compares the old method with the new one before using it |
| Plan capacity with operations | FTE by site, job and month; who to hire, who to cover remotely and what idle hours cost |
| Look past the year | Order book to 2031 and the new work that each year needs |
| Find money that is leaking | Work without a price, work without a time standard, a cancelled study still in the plan |
| Model and govern data | Relational model with keys, one definition per number, data checks, data dictionary |
| Communicate | Findings in plain words, in English and Spanish, with the query that proves each one |

**SQL techniques:** window functions, gaps and islands, range joins on validity dates, `GROUPING
SETS`, `QUALIFY`, survival analysis, anti-joins, semi-additive measures and price-volume-mix.

## Part of a set

This database is the common ground of four other projects:
[clinical-ops-etl](https://github.com/josuebernalr49-source/clinical-ops-etl) cleans the raw exports,
[enrollment-scenario-forecast](https://github.com/josuebernalr49-source/enrollment-scenario-forecast)
projects the active subjects,
[workforce-capacity-planner](https://github.com/josuebernalr49-source/workforce-capacity-planner)
turns the plan into people, and
[pipeline-regression-harness](https://github.com/josuebernalr49-source/pipeline-regression-harness)
proves that a change did not move a number. `planning-db export <project> --out <folder>` writes the
input folder of the two planners.

## Roadmap

- Cash: when each activity is invoiced and collected, not only when it happens.
- A price negotiation model: what increase would keep the 2024 margin.
- A Power BI report on top of the views.

## License and author

Released under the [MIT License](LICENSE). Built by **Josue Bernal**, business planning and analytics
([GitHub](https://github.com/josuebernalr49-source)).
