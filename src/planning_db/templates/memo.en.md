# Budget 2027: decision memo

**To** network management · **From** business planning · **Date** {date}

*Contoso Clinical Network is a fictional company and every number is invented. This page is written by
`planning-db case` from the answers of the database, so it always matches it.*

## What we ask you to approve

1. **A base budget of {revenue:money} of revenue and {margin:money} of contribution margin**, with a range from
   {low:money} to {high:money}.
2. **{hired:n1} new full-time positions** ({hire_cost:money} in 2027) at the sites that grow. {idle_site} covers the
   other {covered:n1} remotely and does not replace the people who leave: it has {idle_fte:n1} free.
3. **A commercial target of {to_sell:money} of new work for 2028**, because the current order book does not
   fill that year.
4. **The new planning method**: from now on, plans follow the real pace of each study, not the pace
   written in the contract.

## The number

{table}

The 2026 estimate is January to November executed plus the planned December. {budget}

{range}

## Why 2026 missed its budget

{bridge}

![From the 2026 budget to the actual revenue]({images}/revenue_bridge{suffix}.png)

The budget and the three reforecasts repeated the same assumption: every late study would still meet
its contract on time. Missing subjects moved to the months that were left, so the pace that
{late_study} needed went from {pace_first:n0} to {pace_last:n0} subjects a month while the real one stayed
between {pace_low:n0} and {pace_high:n0}.

![Planned and real pace by plan]({images}/hockey_stick{suffix}.png)

{method}

## What comes after 2027

{order_book}

![Revenue by year and where it comes from]({images}/order_book{suffix}.png)

## People

{people}

{idle}

![People missing and free by site and month]({images}/capacity_2027{suffix}.png)

{hiring}

## What to fix now

- **Dates to renegotiate.** {late}
- **Prices and times that nobody set.** {blind}
- **Cancelled work in the plan.** {cancelled}
- **Missed visits.** {no_shows}
- **Data entry.** {forms}

## Assumptions and limits

- Prices, supplies and salaries follow their price lists. {squeeze}
- Scenarios are three sets of assumptions about pace, drop-out and start dates. They are not a
  probability range.
- Labor is the cost of the hours that the work needs. Idle hours are paid too, but they are shown
  apart. No team is busy 100% of the time, so not every idle hour is waste.
- A position counts only when the gap lasts three months or more. Shorter gaps are overtime.

## How to check it

Each finding is a query in [questions.md](questions.md). The Excel workbook of the
[latest release](https://github.com/josuebernalr49-source/clinical-planning-database/releases/latest)
has the same budget with live formulas and a scenario selector.
