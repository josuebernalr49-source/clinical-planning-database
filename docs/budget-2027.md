# Budget 2027: decision memo

**To** network management · **From** business planning · **Date** 2026-12-15

*Contoso Clinical Network is a fictional company and every number is invented. This page is written by
`planning-db case` from the answers of the database, so it always matches it.*

## What we ask you to approve

1. **A base budget of $8.0M of revenue and $4.0M of contribution margin**, with a range from
   $6.4M to $8.6M.
2. **3.0 new full-time positions** ($66k in 2027) at the sites that grow. ALB covers the
   other 3.0 remotely and does not replace the people who leave: it has 20.7 free.
3. **A commercial target of $3.1M of new work for 2028**, because the current order book does not
   fill that year.
4. **The new planning method**: from now on, plans follow the real pace of each study, not the pace
   written in the contract.

## The number

| | 2025 actual | 2026 estimate | 2027 pessimistic | 2027 conservative | 2027 optimistic |
|---|---:|---:|---:|---:|---:|
| Activities | 271,298 | 207,532 | 125,492 | 150,660 | 163,021 |
| **Revenue** | **$10,465,899** | **$9,279,095** | **$6,411,623** | **$7,973,513** | **$8,568,883** |
| Variable costs | $3,043,739 | $2,810,972 | $1,951,812 | $2,431,873 | $2,610,049 |
| Labor | $1,904,411 | $1,695,433 | $1,208,544 | $1,527,032 | $1,644,064 |
| **Contribution margin** | **$5,517,749** | **$4,772,690** | **$3,251,267** | **$4,014,609** | **$4,314,770** |
| Margin | 52.7% | 51.4% | 50.7% | 50.3% | 50.4% |
| People needed (average) | 68.8 | 57.7 | 38.3 | 47.7 | 51.4 |

The 2026 estimate is January to November executed plus the planned December. The 2027 budget is $8.0M of revenue, with a range from $6.4M to $8.6M. It is 24% less than 2025, and 28% of it depends on studies that have not started.

46% of the distance between the pessimistic and the optimistic 2027 comes from one study, FJORD-220, which has not started yet. Its start date deserves a weekly follow-up.

## Why 2026 missed its budget

Up to November 2026, revenue is $1.9M below the budget. 90% of the gap is work that did not happen, not prices; LUMEN-118 alone explains 49% of the missing activities.

![From the 2026 budget to the actual revenue](img/revenue_bridge.png)

The budget and the three reforecasts repeated the same assumption: every late study would still meet
its contract on time. Missing subjects moved to the months that were left, so the pace that
LUMEN-118 needed went from 82 to 162 subjects a month while the real one stayed
between 59 and 64.

![Planned and real pace by plan](img/hockey_stick.png)

The 2026 budget assumed that every study would catch up, and missed by 19.4%. Made again with the real pace and only the data of that day, it misses by 5.5%. That is why the 2027 budget changed its method.

## What comes after 2027

With the studies of today, 2028 brings 33% less revenue than 2026, and 2029 72% less. Keeping the size of 2026 takes $3.1M of new work for 2028 and $6.6M for 2029.

![Revenue by year and where it comes from](img/order_book.png)

## People

The growing sites are short of 6.0 full-time people in 2027 while ALB has 20.7 free. Data entry and calls can be done from ALB, so the plan only hires 3.0 ($66k in the year).

If nobody acts, $1.1M of the 2027 payroll (43%) pays hours with no work behind them, and $644k of it is at ALB. Not replacing the people who leave there is the first decision to take.

![People missing and free by site and month](img/capacity_2027.png)

| Site | Job | From | People | Decision | New cost 2027 |
|---|---|---|---:|---|---:|
| EVA | Data Entry Specialist | February 2027 | 1.0 | Cover from ALB | $0 |
| EVA | Call Center Agent | March 2027 | 1.0 | Cover from ALB | $0 |
| EVA | Lab Technician | April 2027 | 0.5 | Hire | $11,489 |
| DUN | Sub-Investigator | June 2027 | 0.5 | Hire | $21,102 |
| DUN | Data Entry Specialist | June 2027 | 0.5 | Cover from ALB | $0 |
| CMB | Study Nurse | July 2027 | 0.5 | Hire | $6,510 |
| EVA | Pharmacist | July 2027 | 0.5 | Hire | $10,212 |
| DUN | Lab Technician | August 2027 | 0.5 | Hire | $5,320 |
| DUN | Call Center Agent | August 2027 | 0.5 | Cover from ALB | $0 |
| EVA | Sub-Investigator | August 2027 | 0.5 | Hire | $11,576 |

## What to fix now

- **Dates to renegotiate.** At the pace of the last six months, 5 of 5 open contracts miss their enrollment date. The worst is LUMEN-118 / ALB, 10 months late.
- **Prices and times that nobody set.** 569 executed visits have no price: about $141k that nobody invoiced. Another 1,107 have no time standard: 3,482 hours that no staffing plan can see.
- **Cancelled work in the plan.** GLACIER-150 was cancelled in October and stayed in the optimistic plan. Left there, it would overstate 2027 by $505k (5.9%).
- **Missed visits.** At BRS, 14.9% of the follow-up visits booked on a Monday are missed; the network average is 7.2%. A call on Friday is the first thing to try.
- **Data entry.** CMB needs 7 days to type in a visit; ALB needs 2. 292 forms are more than 30 days old.

## Assumptions and limits

- Prices, supplies and salaries follow their price lists. The same basket of work left 53.6% of margin in 2024 and will leave 50.4% in 2027: prices grow 3% a year, supplies 5% and salaries 6%.
- Scenarios are three sets of assumptions about pace, drop-out and start dates. They are not a
  probability range.
- Labor is the cost of the hours that the work needs. Idle hours are paid too, but they are shown
  apart. No team is busy 100% of the time, so not every idle hour is waste.
- A position counts only when the gap lasts three months or more. Shorter gaps are overtime.

## How to check it

Each finding is a query in [questions.md](questions.md). The Excel workbook of the
[latest release](https://github.com/josuebernalr49-source/clinical-planning-database/releases/latest)
has the same budget with live formulas and a scenario selector.
