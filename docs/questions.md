# Question book

<!-- Written by `planning-db docs`. Do not edit it by hand. -->

Each question is one SQL file in [src/planning_db/sql/questions](../src/planning_db/sql/questions). Run one with `planning-db ask 13`, or change it and run it in the [web explorer](https://josuebernalr49-source.github.io/clinical-planning-database/).

## Operations

### 1. How much work did each site execute every year?

*¿Cuánto trabajo ejecutó cada centro por año?*

The first number every review asks for. Only the months already closed this year are compared, so an unfinished year does not look like a fall.

**SQL:** window functions, same-period comparison

```sql
WITH yearly AS (
    SELECT year(e.month) AS year, e.site_code, count(*) AS activities
    FROM mart.executed_activity AS e
    CROSS JOIN settings AS cfg
    WHERE month(e.month) <= month(cfg.cutoff_month)  -- January to the last complete month, every year
    GROUP BY ALL
)
SELECT
    year,
    site_code,
    activities,
    round(100.0 * activities / sum(activities) OVER (PARTITION BY year), 1) AS share_pct,
    round(100.0 * (activities / lag(activities) OVER (PARTITION BY site_code ORDER BY year) - 1), 1) AS growth_pct
FROM yearly
ORDER BY year, site_code;
```

| year | site_code | activities | share_pct | growth_pct |
|---:|---|---:|---:|---:|
| 2021 | ALB | 3,423 | 44.7% | – |
| 2021 | CMB | 4,242 | 55.3% | – |
| 2022 | ALB | 1,534 | 10.4% | -55.2% |
| 2022 | BRS | 7,495 | 50.8% | – |
| 2022 | CMB | 5,179 | 35.1% | 22.1% |
| 2022 | DUN | 548 | 3.7% | – |
| 2023 | ALB | 55,799 | 41.7% | 3,537.5% |
| 2023 | BRS | 34,269 | 25.6% | 357.2% |

*First 8 of 21 rows.*

### 2. How much of the 2026 budget did each study execute?

*¿Qué parte del presupuesto 2026 ejecutó cada estudio?*

Shows where the year was lost. Data queries are left out because the budget never includes them.

**SQL:** plan versions, conditional aggregation

```sql
SELECT
    study_code,
    round(sum(planned_quantity)) AS planned,
    round(sum(actual_quantity)) AS executed,
    round(sum(actual_quantity) - sum(planned_quantity)) AS difference,
    round(100.0 * sum(actual_quantity) / nullif(sum(planned_quantity), 0), 1) AS achieved_pct
FROM mart.plan_vs_actual
WHERE version_id = 'BUD-2026' AND scenario = 'Conservative' AND activity_type <> 'Data query'
GROUP BY study_code
ORDER BY achieved_pct, study_code;
```

| study_code | planned | executed | difference | achieved_pct |
|---|---:|---:|---:|---:|
| LUMEN-118 | 66,304 | 49,303 | -17,001 | 74.4% |
| CORAL-205 | 31,122 | 23,720 | -7,402 | 76.2% |
| ATLAS-301 | 78,791 | 69,111 | -9,680 | 87.7% |
| EMBER-404 | 31,852 | 30,996 | -856 | 97.3% |
| HARBOR-330 | 10,862 | 10,919 | 57 | 100.5% |

### 3. On which days and at which sites do people miss their visits?

*¿Qué días y en qué centros falta la gente a sus visitas?*

A missed visit leaves a nurse waiting and pushes the calendar. Knowing the pattern tells where to overbook or call the day before.

**SQL:** rates from an event log, weekday analysis

```sql
SELECT
    l.site_code,
    isodow(a.scheduled_on) AS day_number,
    dayname(a.scheduled_on) AS weekday,
    count(*) AS booked,
    count(*) FILTER (WHERE a.status = 'No show') AS missed,
    round(100.0 * count(*) FILTER (WHERE a.status = 'No show') / count(*), 1) AS no_show_pct
FROM appointment AS a
JOIN activity AS act ON act.activity_id = a.activity_id
JOIN location AS l ON l.location_id = a.location_id
CROSS JOIN settings AS cfg
WHERE a.scheduled_on < cfg.as_of_date
  AND act.activity_type = 'Scheduled visit'
  AND act.day_offset > 0  -- follow-up visits
GROUP BY ALL
ORDER BY l.site_code, day_number;
```

| site_code | day_number | weekday | booked | missed | no_show_pct |
|---|---:|---|---:|---:|---:|
| ALB | 1 | Monday | 13,774 | 1,102 | 8.0% |
| ALB | 2 | Tuesday | 5,835 | 275 | 4.7% |
| ALB | 3 | Wednesday | 5,035 | 200 | 4.0% |
| ALB | 4 | Thursday | 4,836 | 215 | 4.4% |
| ALB | 5 | Friday | 5,106 | 306 | 6.0% |
| BRS | 1 | Monday | 3,851 | 573 | 14.9% |
| BRS | 2 | Tuesday | 1,298 | 119 | 9.2% |
| BRS | 3 | Wednesday | 1,205 | 111 | 9.2% |

*First 8 of 20 rows.*

### 4. How many visits happened inside the window the protocol allows?

*¿Cuántas visitas ocurrieron dentro de la ventana que permite el protocolo?*

A visit outside its window is a protocol deviation. Sponsors look at this before giving a site another study.

**SQL:** quantiles, filtered aggregates

```sql
SELECT
    e.study_code,
    count(*) AS visits,
    round(100.0 * count(*) FILTER (WHERE abs(e.performed_on - e.target_on) <= act.window_days) / count(*), 1) AS inside_pct,
    round(100.0 * count(*) FILTER (WHERE e.target_on - e.performed_on > act.window_days) / count(*), 1) AS too_early_pct,
    round(100.0 * count(*) FILTER (WHERE e.performed_on - e.target_on > act.window_days) / count(*), 1) AS too_late_pct,
    quantile_cont(abs(e.performed_on - e.target_on), 0.9) AS p90_days_off
FROM mart.executed_activity AS e
JOIN activity AS act ON act.activity_id = e.activity_id
WHERE e.target_on IS NOT NULL AND act.window_days > 0 AND e.activity_type = 'Scheduled visit'
GROUP BY e.study_code
ORDER BY inside_pct, e.study_code;
```

| study_code | visits | inside_pct | too_early_pct | too_late_pct | p90_days_off |
|---|---:|---:|---:|---:|---:|
| BOREAL-102 | 759 | 91.3% | 0.3% | 8.4% | 6 |
| KESTREL-207 | 1,291 | 91.7% | 0.7% | 7.6% | 9 |
| LUMEN-118 | 4,427 | 94.8% | 0.8% | 4.3% | 12 |
| ATLAS-301 | 16,361 | 95.1% | 0.8% | 4.1% | 12 |
| DUNE-110 | 4,525 | 95.7% | 0.7% | 3.7% | 12 |
| HARBOR-330 | 11,814 | 95.8% | 0.7% | 3.4% | 14 |
| CORAL-205 | 6,891 | 97.1% | 0.6% | 2.3% | 10 |
| EMBER-404 | 2,080 | 97.4% | 1.3% | 1.3% | 23 |

### 5. How long does data entry take, and how many forms are pending?

*¿Cuánto tarda la digitación y cuántos formularios están pendientes?*

Work that is not in the case report form cannot be invoiced or analyzed. The old tail matters more than the total.

**SQL:** medians and percentiles, aging of a backlog

```sql
SELECT
    e.site_code,
    median(e.crf_entered_on - e.performed_on) FILTER (WHERE e.performed_on >= cfg.as_of_date - 365) AS median_days,
    quantile_cont(e.crf_entered_on - e.performed_on, 0.9)
        FILTER (WHERE e.performed_on >= cfg.as_of_date - 365) AS p90_days,
    count(*) FILTER (WHERE e.status = 'Closed') AS pending,
    count(*) FILTER (WHERE e.status = 'Closed' AND e.performed_on < cfg.as_of_date - 30) AS older_than_30_days,
    max(cfg.as_of_date - e.performed_on) FILTER (WHERE e.status = 'Closed') AS oldest_days
FROM mart.executed_activity AS e
CROSS JOIN settings AS cfg
WHERE e.activity_type IN ('Scheduled visit', 'Unscheduled visit')
GROUP BY e.site_code
ORDER BY older_than_30_days DESC, e.site_code;
```

| site_code | median_days | p90_days | pending | older_than_30_days | oldest_days |
|---|---:|---:|---:|---:|---:|
| CMB | 7 | 19 | 163 | 119 | 2,050 |
| ALB | 2 | 6 | 220 | 99 | 2,055 |
| BRS | 3 | 9 | 113 | 62 | 1,562 |
| DUN | – | – | 12 | 12 | 1,323 |

## Subjects

### 6. How many subjects were active each month, and why did the number change?

*¿Cuántos sujetos hubo activos cada mes y por qué cambió la cifra?*

Every cost per subject hangs on this number. The roll-forward must close: opening + entries - exits = closing.

**SQL:** roll-forward, cumulative sums instead of exploding rows

```sql
SELECT
    month,
    sum(opening) AS opening,
    sum(entries) AS entries,
    sum(exits) AS exits,
    sum(closing) AS closing
FROM mart.subject_balance
GROUP BY month
ORDER BY month;
```

| month | opening | entries | exits | closing |
|---|---:|---:|---:|---:|
| Feb 2021 | 0 | 15 | 0 | 15 |
| Mar 2021 | 15 | 24 | 0 | 39 |
| Apr 2021 | 39 | 30 | 1 | 68 |
| May 2021 | 68 | 131 | 88 | 111 |
| Jun 2021 | 111 | 198 | 155 | 154 |
| Jul 2021 | 154 | 218 | 219 | 153 |
| Aug 2021 | 153 | 243 | 245 | 151 |
| Sep 2021 | 151 | 256 | 275 | 132 |

*First 8 of 70 rows.*

### 7. How many different subjects were active in each year?

*¿Cuántos sujetos distintos estuvieron activos en cada año?*

A subject active from February to April costs money that year even though December no longer shows them. Opening + entries counts each person once.

**SQL:** semi-additive measures, filtered sums

```sql
SELECT
    year(month) AS year,
    study_code,
    coalesce(sum(opening) FILTER (WHERE month(month) = 1), 0) AS opening,
    sum(entries) AS entries,
    sum(exits) AS exits,
    coalesce(sum(opening) FILTER (WHERE month(month) = 1), 0) + sum(entries) AS active_in_year
FROM mart.subject_balance
GROUP BY ALL
HAVING active_in_year > 0
ORDER BY year, study_code;
```

| year | study_code | opening | entries | exits | active_in_year |
|---:|---|---:|---:|---:|---:|
| 2021 | BOREAL-102 | 0 | 157 | 116 | 157 |
| 2021 | IRIS-012 | 0 | 1,616 | 1,616 | 1,616 |
| 2022 | BOREAL-102 | 41 | 0 | 41 | 41 |
| 2022 | DUNE-110 | 0 | 103 | 1 | 103 |
| 2022 | EMBER-404 | 0 | 618 | 24 | 618 |
| 2022 | HARBOR-330 | 0 | 301 | 2 | 301 |
| 2022 | IRIS-012 | 0 | 742 | 742 | 742 |
| 2023 | ATLAS-301 | 0 | 1,280 | 50 | 1,280 |

*First 8 of 32 rows.*

### 8. Which studies will miss their enrollment deadline, and by how much?

*¿Qué estudios no van a cumplir su fecha de enrolamiento y por cuánto?*

At the pace of the last six months, not at the pace of the contract. It is the question that changed how the 2027 budget was built.

**SQL:** run rate, date arithmetic

```sql
WITH enrolled AS (
    SELECT
        t.study_code,
        t.site_code,
        count(*) FILTER (WHERE t.entry_month <= cfg.cutoff_month) AS enrolled,
        count(*) FILTER (WHERE t.entry_month BETWEEN cfg.cutoff_month - INTERVAL 5 MONTH AND cfg.cutoff_month) / 6.0 AS monthly_pace
    FROM mart.subject_timeline AS t
    CROSS JOIN settings AS cfg
    GROUP BY ALL
)
SELECT
    c.study_code || ' / ' || c.site_code AS study_site,
    c.contracted_subjects AS contracted,
    e.enrolled,
    round(100.0 * e.enrolled / c.contracted_subjects, 1) AS enrolled_pct,
    round(e.monthly_pace, 1) AS monthly_pace,
    c.enrollment_closes_on AS contract_closes,
    (cfg.cutoff_month + to_months(ceil((c.contracted_subjects - e.enrolled) / e.monthly_pace)::INTEGER))::DATE AS projected_month,
    greatest(datediff('month', c.enrollment_closes_on, projected_month), 0) AS months_late
FROM study_site AS c
JOIN study AS st ON st.study_code = c.study_code AND st.status = 'Backlog' AND st.parent_study IS NULL
JOIN enrolled AS e ON e.study_code = c.study_code AND e.site_code = c.site_code
CROSS JOIN settings AS cfg
WHERE c.enrollment_closes_on > cfg.cutoff_month AND e.enrolled < c.contracted_subjects
ORDER BY months_late DESC, study_site;
```

| study_site | contracted | enrolled | enrolled_pct | monthly_pace | contract_closes | projected_month | months_late |
|---|---:|---:|---:|---:|---|---|---:|
| LUMEN-118 / ALB | 2,400 | 1,549 | 64.5% | 63.2 | Mar 2027 | Jan 2028 | 10 |
| CORAL-205 / CMB | 850 | 579 | 68.1% | 17.5 | Jun 2027 | Mar 2028 | 9 |
| ATLAS-301 / BRS | 2,400 | 2,173 | 90.5% | 55.7 | Dec 2026 | Apr 2027 | 4 |
| CORAL-205 / ALB | 1,900 | 1,527 | 80.4% | 40.2 | Jun 2027 | Sep 2027 | 3 |
| ATLAS-301 / ALB | 4,800 | 4,686 | 97.6% | 110.2 | Dec 2026 | Jan 2027 | 1 |

### 9. How long do subjects stay? Younger against older adults in ATLAS-301

*¿Cuánto permanecen los sujetos? Adultos jóvenes y mayores en ATLAS-301*

Counting the drop-outs alone understates the problem: people who enrolled last month had no time to leave. The Kaplan-Meier estimate handles them.

**SQL:** survival analysis in SQL, product of a window as exp(sum(ln))

```sql
WITH followed AS (
    SELECT
        t.cohort,
        t.state = 'Withdrawn' AS left_study,
        floor((coalesce(t.exit_on, cfg.as_of_date) - t.entry_on) / 30.4375)::INTEGER AS months_followed
    FROM mart.subject_timeline AS t
    CROSS JOIN settings AS cfg
    WHERE t.study_code = 'ATLAS-301'
),
at_risk AS (
    SELECT
        f.cohort,
        n.month_number,
        count(*) FILTER (WHERE f.months_followed >= n.month_number) AS subjects,
        count(*) FILTER (WHERE f.months_followed = n.month_number AND f.left_study) AS drop_outs
    FROM followed AS f
    CROSS JOIN (SELECT unnest(range(0, 12)) AS month_number) AS n
    GROUP BY ALL
)
SELECT
    cohort,
    month_number,
    subjects,
    drop_outs,
    round(100.0 * exp(sum(ln(1.0 - drop_outs / subjects)) OVER (PARTITION BY cohort ORDER BY month_number)), 1) AS still_in_study_pct
FROM at_risk
ORDER BY cohort, month_number;
```

| cohort | month_number | subjects | drop_outs | still_in_study_pct |
|---|---:|---:|---:|---:|
| Adults 18-64 | 0 | 4,140 | 70 | 98.3% |
| Adults 18-64 | 1 | 3,994 | 66 | 96.7% |
| Adults 18-64 | 2 | 3,834 | 64 | 95.1% |
| Adults 18-64 | 3 | 3,669 | 59 | 93.5% |
| Adults 18-64 | 4 | 3,530 | 47 | 92.3% |
| Adults 18-64 | 5 | 3,404 | 48 | 91.0% |
| Adults 18-64 | 6 | 3,264 | 57 | 89.4% |
| Adults 18-64 | 7 | 3,106 | 51 | 87.9% |

*First 8 of 24 rows.*

### 10. How many people do we call to enroll one subject?

*¿A cuántas personas llamamos para enrolar a un sujeto?*

The call center and the screening visits are paid for everyone, not only for those who enroll. The funnel gives the real cost of one enrollment.

**SQL:** funnel analysis, semi-join with EXISTS

```sql
WITH people AS (
    SELECT
        s.study_code,
        st.counts_as_active AS enrolled,
        EXISTS (
            SELECT 1
            FROM mart.executed_activity AS e
            WHERE e.subject_id = s.subject_id AND e.activity_name = 'Screening'
        ) AS screened
    FROM subject AS s
    JOIN subject_state AS st ON st.state = s.state
    WHERE s.mother_subject_id IS NULL  -- infants are never called
)
SELECT
    study_code,
    count(*) AS called,
    count(*) FILTER (WHERE screened) AS screened,
    count(*) FILTER (WHERE enrolled) AS enrolled,
    round(100.0 * count(*) FILTER (WHERE screened AND NOT enrolled) / nullif(count(*) FILTER (WHERE screened), 0), 1) AS screen_failure_pct,
    round(count(*) / count(*) FILTER (WHERE enrolled), 2) AS calls_per_enrolled
FROM people
GROUP BY study_code
ORDER BY calls_per_enrolled DESC, study_code;
```

| study_code | called | screened | enrolled | screen_failure_pct | calls_per_enrolled |
|---|---:|---:|---:|---:|---:|
| BOREAL-102 | 275 | 242 | 157 | 35.1% | 1.75 |
| LUMEN-118 | 2,362 | 2,067 | 1,568 | 24.1% | 1.51 |
| ATLAS-301 | 9,730 | 8,550 | 6,906 | 19.2% | 1.41 |
| DUNE-110 | 1,423 | 1,252 | 1,039 | 17.0% | 1.37 |
| HARBOR-330 | 3,318 | 2,920 | 2,424 | 17.0% | 1.37 |
| KESTREL-207 | 844 | 743 | 617 | 17.0% | 1.37 |
| CORAL-205 | 3,084 | 2,706 | 2,367 | 12.5% | 1.30 |
| EMBER-404 | 3,297 | 3,033 | 2,881 | 5.0% | 1.14 |

*First 8 of 9 rows.*

## Money

### 11. Which studies make money? 2026 up to the last complete month

*¿Qué estudios dejan dinero? 2026 hasta el último mes completo*

The busiest study is not the most profitable one. Margin per hour tells where an extra hour of the team is worth more.

**SQL:** contribution margin, ratio of sums

```sql
SELECT
    m.study_code,
    round(sum(m.quantity)) AS activities,
    round(100.0 * sum(m.quantity) / sum(sum(m.quantity)) OVER (), 1) AS activity_share_pct,
    round(sum(m.revenue_usd)) AS revenue_usd,
    round(100.0 * sum(m.revenue_usd) / sum(sum(m.revenue_usd)) OVER (), 1) AS revenue_share_pct,
    round(sum(coalesce(m.revenue_usd, 0) - coalesce(m.variable_cost_usd, 0) - coalesce(m.labor_usd, 0))) AS margin_usd,
    round(100.0 * sum(coalesce(m.revenue_usd, 0) - coalesce(m.variable_cost_usd, 0) - coalesce(m.labor_usd, 0)) / sum(m.revenue_usd), 1) AS margin_pct,
    round(sum(coalesce(m.revenue_usd, 0) - coalesce(m.variable_cost_usd, 0) - coalesce(m.labor_usd, 0)) / sum(m.hours), 2) AS margin_per_hour_usd
FROM mart.activity_month AS m
WHERE m.series = 'Actual' AND year(m.month) = 2026
GROUP BY m.study_code
HAVING sum(m.revenue_usd) > 1000
ORDER BY margin_per_hour_usd DESC, m.study_code;
```

| study_code | activities | activity_share_pct | revenue_usd | revenue_share_pct | margin_usd | margin_pct | margin_per_hour_usd |
|---|---:|---:|---:|---:|---:|---:|---:|
| HARBOR-330 | 11,767 | 6.1% | $920,937 | 10.6% | $504,789 | 54.8% | $62.01 |
| CORAL-205 | 25,959 | 13.5% | $1,675,386 | 19.4% | $822,686 | 49.1% | $39.73 |
| ATLAS-301 | 72,562 | 37.6% | $3,832,694 | 44.3% | $1,911,010 | 49.9% | $39.44 |
| EMBER-404 | 31,632 | 16.4% | $358,202 | 4.1% | $222,579 | 62.1% | $39.27 |
| LUMEN-118 | 50,836 | 26.4% | $1,861,111 | 21.5% | $980,447 | 52.7% | $37.94 |

### 12. How much do we depend on our biggest sponsors?

*¿Cuánto dependemos de los patrocinadores más grandes?*

If one contract stops, how much revenue leaves with it? Compares the real 2026 with the base budget of 2027.

**SQL:** Pareto analysis, cumulative share

```sql
WITH revenue AS (
    SELECT
        CASE p.series WHEN 'Actual' THEN '2026 actual' ELSE '2027 budget' END AS period,
        sp.sponsor_name,
        sum(p.revenue_usd) AS revenue_usd
    FROM mart.pnl_month AS p
    JOIN sponsor AS sp ON sp.sponsor_id = p.sponsor_id
    WHERE (p.series = 'Actual' AND year(p.month) = 2026)
       OR (p.series = 'Conservative' AND year(p.month) = 2027)
    GROUP BY ALL
)
SELECT
    period,
    sponsor_name,
    round(revenue_usd) AS revenue_usd,
    round(100.0 * revenue_usd / sum(revenue_usd) OVER (PARTITION BY period), 1) AS share_pct,
    round(100.0 * sum(revenue_usd) OVER (PARTITION BY period ORDER BY revenue_usd DESC)
        / sum(revenue_usd) OVER (PARTITION BY period), 1) AS cumulative_pct
FROM revenue
ORDER BY period, revenue_usd DESC, sponsor_name;
```

| period | sponsor_name | revenue_usd | share_pct | cumulative_pct |
|---|---|---:|---:|---:|
| 2026 actual | Fabrikam Biologics | $3,832,694 | 44.3% | 44.3% |
| 2026 actual | Litware Therapeutics | $2,782,048 | 32.2% | 76.5% |
| 2026 actual | Northwind Vaccines | $1,675,386 | 19.4% | 95.9% |
| 2026 actual | Proseware Health Institute | $358,202 | 4.1% | 100.0% |
| 2027 budget | Fabrikam Biologics | $3,496,340 | 43.8% | 43.8% |
| 2027 budget | Litware Therapeutics | $2,264,412 | 28.4% | 72.2% |
| 2027 budget | Northwind Vaccines | $2,174,803 | 27.3% | 99.5% |
| 2027 budget | Proseware Health Institute | $37,958 | 0.5% | 100.0% |

### 13. What does the 2027 budget look like in each scenario?

*¿Cómo queda el presupuesto 2027 en cada escenario?*

Splits the money already signed (backlog) from the money that depends on studies that have not started (pipeline).

**SQL:** scenario comparison, share of a total

```sql
SELECT
    p.series AS scenario,
    p.study_status,
    round(sum(p.quantity)) AS activities,
    round(sum(p.revenue_usd)) AS revenue_usd,
    round(100.0 * sum(p.revenue_usd) / sum(sum(p.revenue_usd)) OVER (PARTITION BY p.series), 1) AS revenue_share_pct,
    round(sum(p.variable_cost_usd)) AS variable_cost_usd,
    round(sum(p.labor_usd)) AS labor_usd,
    round(sum(p.margin_usd)) AS margin_usd
FROM mart.pnl_month AS p
JOIN scenario AS c ON c.scenario = p.series
WHERE year(p.month) = 2027
GROUP BY p.series, p.study_status, c.sort_order
ORDER BY c.sort_order, p.study_status;
```

| scenario | study_status | activities | revenue_usd | revenue_share_pct | variable_cost_usd | labor_usd | margin_usd |
|---|---|---:|---:|---:|---:|---:|---:|
| Pessimistic | Backlog | 112,800 | $5,306,288 | 82.8% | $1,598,064 | $976,463 | $2,731,761 |
| Pessimistic | Pipeline | 12,692 | $1,105,335 | 17.2% | $353,748 | $232,081 | $519,506 |
| Conservative | Backlog | 122,759 | $5,761,485 | 72.3% | $1,738,126 | $1,060,661 | $2,962,697 |
| Conservative | Pipeline | 27,901 | $2,212,029 | 27.7% | $693,747 | $466,370 | $1,051,912 |
| Optimistic | Backlog | 132,087 | $6,122,054 | 71.4% | $1,842,841 | $1,128,228 | $3,150,985 |
| Optimistic | Pipeline | 30,933 | $2,446,829 | 28.6% | $767,208 | $515,835 | $1,163,785 |

### 14. Why did 2026 revenue miss the budget? Volume, mix or price

*¿Por qué el ingreso 2026 no llegó al presupuesto? Volumen, mezcla o precio*

"We are below budget" is not an answer. The bridge says how much came from doing less, from doing cheaper work and from prices that grew less than assumed.

**SQL:** price-volume-mix analysis, range joins on validity dates

```sql
WITH lines AS (
    SELECT
        v.planned_quantity,
        v.actual_quantity,
        before.price_usd * (1 + ver.assumed_price_growth) AS budget_price,
        today.price_usd AS actual_price
    FROM mart.plan_vs_actual AS v
    JOIN plan_version AS ver ON ver.version_id = v.version_id
    JOIN activity_price AS before  -- prices in force when the budget was published
        ON before.activity_id = v.activity_id AND before.site_code = v.site_code
       AND ver.published_on BETWEEN before.valid_from AND before.valid_to
    JOIN activity_price AS today  -- prices really applied
        ON today.activity_id = v.activity_id AND today.site_code = v.site_code
       AND v.month BETWEEN today.valid_from AND today.valid_to
    WHERE v.version_id = 'BUD-2026' AND v.scenario = 'Conservative' AND v.activity_type <> 'Data query'
),
totals AS (
    SELECT
        sum(planned_quantity) AS planned_quantity,
        sum(actual_quantity) AS actual_quantity,
        sum(planned_quantity * budget_price) AS budget,
        sum(actual_quantity * budget_price) AS actual_at_budget_price,
        sum(actual_quantity * actual_price) AS actual
    FROM lines
)
SELECT step_number, step, round(amount) AS amount_usd, round(100.0 * amount / budget, 1) AS of_budget_pct
FROM totals
CROSS JOIN LATERAL (
    VALUES
        (1, 'Budget', budget),
        (2, 'Volume', (actual_quantity - planned_quantity) * budget / planned_quantity),
        (3, 'Mix', actual_at_budget_price - actual_quantity * budget / planned_quantity),
        (4, 'Price', actual - actual_at_budget_price),
        (5, 'Actual', actual)
) AS bridge (step_number, step, amount)
ORDER BY step_number;
```

| step_number | step | amount_usd | of_budget_pct |
|---:|---|---:|---:|
| 1 | Budget | $10,511,231 | 100.0% |
| 2 | Volume | -$1,673,603 | -15.9% |
| 3 | Mix | -$21,404 | -0.2% |
| 4 | Price | -$167,894 | -1.6% |
| 5 | Actual | $8,648,329 | 82.3% |

### 15. Does the same work still leave the same margin?

*¿El mismo trabajo sigue dejando el mismo margen?*

Reprices the real work of 2026 with the prices and costs of every year. Volume cannot hide the trend, because the basket never changes.

**SQL:** constant-basket index, repricing with range joins

```sql
WITH basket AS (
    SELECT e.site_code, e.activity_id, count(*) AS quantity
    FROM mart.executed_activity AS e
    CROSS JOIN settings AS cfg
    WHERE year(e.month) = 2026 AND e.month <= cfg.cutoff_month
    GROUP BY ALL
)
SELECT
    year(p.valid_from) AS year,
    round(sum(b.quantity * p.price_usd)) AS revenue_usd,
    round(sum(b.quantity * p.variable_cost_usd)) AS variable_cost_usd,
    round(sum(b.quantity * l.labor_usd_per_unit)) AS labor_usd,
    round(100.0 * (1 - sum(b.quantity * (p.variable_cost_usd + coalesce(l.labor_usd_per_unit, 0))) / sum(b.quantity * p.price_usd)), 1) AS margin_pct
FROM basket AS b
JOIN activity_price AS p ON p.activity_id = b.activity_id AND p.site_code = b.site_code
LEFT JOIN mart.unit_labor AS l
    ON l.activity_id = b.activity_id AND l.site_code = b.site_code AND l.valid_from = p.valid_from
WHERE year(p.valid_from) >= 2024
GROUP BY ALL
ORDER BY year;
```

| year | revenue_usd | variable_cost_usd | labor_usd | margin_pct |
|---:|---:|---:|---:|---:|
| 2024 | $8,151,928 | $2,382,419 | $1,396,559 | 53.6% |
| 2025 | $8,396,404 | $2,501,306 | $1,480,308 | 52.6% |
| 2026 | $8,648,329 | $2,626,125 | $1,569,177 | 51.5% |
| 2027 | $8,907,794 | $2,757,777 | $1,663,300 | 50.4% |
| 2028 | $9,174,979 | $2,895,623 | $1,763,094 | 49.2% |
| 2029 | $9,449,992 | $3,039,932 | $1,869,014 | 48.1% |
| 2030 | $9,733,943 | $3,192,351 | $1,980,950 | 46.9% |
| 2031 | $10,025,832 | $3,352,365 | $2,099,898 | 45.6% |

### 16. What work did we do that nobody priced or timed?

*¿Qué trabajo hicimos que nadie valorizó o nadie midió?*

A missing price is revenue that never gets invoiced; a missing time standard is work that no staffing plan can see. The estimate uses similar activities of the same site.

**SQL:** anti-joins, imputation from peers

```sql
WITH done AS (
    SELECT e.site_code, e.activity_id, e.activity_type, count(*) AS quantity, min(e.performed_on) AS first_on, max(e.performed_on) AS last_on
    FROM mart.executed_activity AS e
    GROUP BY ALL
),
peers AS (
    SELECT p.site_code, act.activity_type, avg(p.price_usd) AS price_usd, avg(l.hours_per_unit) AS hours
    FROM activity_price AS p
    JOIN activity AS act ON act.activity_id = p.activity_id
    LEFT JOIN mart.unit_labor AS l
        ON l.activity_id = p.activity_id AND l.site_code = p.site_code AND l.valid_from = p.valid_from
    CROSS JOIN settings AS cfg
    WHERE cfg.cutoff_month BETWEEN p.valid_from AND p.valid_to
    GROUP BY ALL
)
SELECT
    'No price' AS gap, act.study_code, act.activity_name, d.site_code, d.quantity, d.last_on,
    round(d.quantity * peers.price_usd) AS revenue_at_risk_usd,
    NULL AS hidden_hours
FROM done AS d
JOIN activity AS act ON act.activity_id = d.activity_id
JOIN peers ON peers.site_code = d.site_code AND peers.activity_type = d.activity_type
WHERE NOT EXISTS (SELECT 1 FROM activity_price AS p WHERE p.activity_id = d.activity_id AND p.site_code = d.site_code)
UNION ALL
SELECT
    'No time standard', act.study_code, act.activity_name, d.site_code, d.quantity, d.last_on,
    NULL,
    round(d.quantity * peers.hours)
FROM done AS d
JOIN activity AS act ON act.activity_id = d.activity_id
JOIN peers ON peers.site_code = d.site_code AND peers.activity_type = d.activity_type
WHERE NOT EXISTS (SELECT 1 FROM time_standard AS t WHERE t.activity_id = d.activity_id AND t.site_code = d.site_code)
ORDER BY gap, study_code, activity_name, site_code;
```

| gap | study_code | activity_name | site_code | quantity | last_on | revenue_at_risk_usd | hidden_hours |
|---|---|---|---|---:|---|---:|---:|
| No price | CORAL-205 | Unscheduled Visit | CMB | 285 | 2026-12-14 | $41,798 | – |
| No price | LUMEN-118 Substudy | Substudy Visit B | ALB | 284 | 2026-12-14 | $98,833 | – |
| No time standard | HARBOR-330 | Extension Month 6 | ALB | 1,107 | 2026-12-14 | – | 3,482 |

## Staffing

### 17. Where will people be missing, and where will they be idle in 2027?

*¿Dónde faltará gente y dónde sobrará en 2027?*

The network total hides the problem: one site can have idle people while another one cannot open. Positive = people missing.

**SQL:** capacity against demand, business-day calendars

```sql
SELECT
    c.site_code,
    c.month,
    round(sum(c.fte_required), 1) AS fte_required,
    round(coalesce(sum(c.fte_available), 0), 1) AS fte_available,
    round(sum(c.fte_gap), 1) AS fte_gap,
    round(100.0 * sum(c.fte_required) / nullif(sum(c.fte_available), 0), 1) AS utilization_pct
FROM mart.capacity_month AS c
WHERE c.series = 'Conservative' AND year(c.month) = 2027
GROUP BY ALL
ORDER BY c.site_code, c.month;
```

| site_code | month | fte_required | fte_available | fte_gap | utilization_pct |
|---|---|---:|---:|---:|---:|
| ALB | Jan 2027 | 35.9 | 51.5 | -15.6 | 69.7% |
| ALB | Feb 2027 | 37.5 | 51.5 | -14.0 | 72.7% |
| ALB | Mar 2027 | 31.9 | 51.5 | -19.6 | 62.0% |
| ALB | Apr 2027 | 33.0 | 51.5 | -18.5 | 64.0% |
| ALB | May 2027 | 33.6 | 51.5 | -17.9 | 65.3% |
| ALB | Jun 2027 | 30.1 | 51.5 | -21.4 | 58.4% |
| ALB | Jul 2027 | 29.0 | 51.5 | -22.5 | 56.4% |
| ALB | Aug 2027 | 29.3 | 51.5 | -22.2 | 56.9% |

*First 8 of 60 rows.*

### 18. Who do we have to hire in 2027, where and from which month?

*¿A quién hay que contratar en 2027, dónde y desde qué mes?*

Turns the gap into a decision. Gaps shorter than three months are overtime, and a job that can be done remotely may be covered by a site with idle people.

**SQL:** gaps and islands, best match with QUALIFY, salary in force

```sql
WITH gaps AS (
    SELECT
        c.site_code, c.role_id, c.month, c.fte_gap,
        -- consecutive months share the same island number
        date_diff('month', DATE '2000-01-01', c.month)
            - row_number() OVER (PARTITION BY c.site_code, c.role_id ORDER BY c.month) AS island
    FROM mart.capacity_month AS c
    CROSS JOIN settings AS cfg
    WHERE c.series = 'Conservative' AND year(c.month) = 2027 AND c.fte_gap > 0.1 * cfg.scale
),
islands AS (
    SELECT
        g.site_code, g.role_id,
        min(g.month) AS from_month,
        max(g.month) AS to_month,
        count(*) AS months_short,
        avg(g.fte_gap) AS average_gap,
        max(g.fte_gap) AS peak_gap,
        ceil(avg(g.fte_gap) / (0.5 * cfg.scale)) * 0.5 * cfg.scale AS needed_fte  -- half-time steps
    FROM gaps AS g
    CROSS JOIN settings AS cfg
    GROUP BY g.site_code, g.role_id, g.island, cfg.scale
    HAVING count(*) >= 3
),
helpers AS (  -- the site with most free people in the same job while the gap lasts
    SELECT i.site_code, i.role_id, i.from_month, c.site_code AS helper, -avg(c.fte_gap) AS free_fte
    FROM islands AS i
    JOIN role AS r ON r.role_id = i.role_id AND r.works_remotely
    JOIN mart.capacity_month AS c
        ON c.series = 'Conservative' AND c.role_id = i.role_id AND c.site_code <> i.site_code
       AND c.month BETWEEN i.from_month AND i.to_month
    GROUP BY i.site_code, i.role_id, i.from_month, c.site_code
    QUALIFY row_number() OVER (
        PARTITION BY i.site_code, i.role_id, i.from_month ORDER BY free_fte DESC, helper
    ) = 1
)
SELECT
    i.site_code,
    r.role_name,
    i.from_month,
    i.to_month,
    i.months_short,
    round(i.average_gap, 2) AS average_gap_fte,
    round(i.peak_gap, 2) AS peak_gap_fte,
    i.needed_fte,
    CASE WHEN h.free_fte >= i.needed_fte THEN 'Cover from ' || h.helper ELSE 'Hire' END AS decision,
    CASE WHEN decision = 'Hire' THEN round(i.needed_fte * c.monthly_cost_usd * i.months_short) ELSE 0 END
        AS new_cost_2027_usd
FROM islands AS i
JOIN role AS r ON r.role_id = i.role_id
JOIN role_cost AS c
    ON c.site_code = i.site_code AND c.role_id = i.role_id AND i.from_month BETWEEN c.valid_from AND c.valid_to
LEFT JOIN helpers AS h
    ON h.site_code = i.site_code AND h.role_id = i.role_id AND h.from_month = i.from_month
ORDER BY i.from_month, i.site_code, r.sort_order;
```

| site_code | role_name | from_month | to_month | months_short | average_gap_fte | peak_gap_fte | needed_fte | decision | new_cost_2027_usd |
|---|---|---|---|---:|---:|---:|---:|---|---:|
| EVA | Data Entry Specialist | Feb 2027 | Dec 2027 | 11 | 0.75 | 1.30 | 1.0 | Cover from ALB | $0 |
| EVA | Call Center Agent | Mar 2027 | Dec 2027 | 10 | 0.54 | 0.87 | 1.0 | Cover from ALB | $0 |
| EVA | Lab Technician | Apr 2027 | Dec 2027 | 9 | 0.26 | 0.39 | 0.5 | Hire | $11,489 |
| DUN | Sub-Investigator | Jun 2027 | Dec 2027 | 7 | 0.22 | 0.30 | 0.5 | Hire | $21,102 |
| DUN | Data Entry Specialist | Jun 2027 | Dec 2027 | 7 | 0.32 | 0.43 | 0.5 | Cover from ALB | $0 |
| CMB | Study Nurse | Jul 2027 | Dec 2027 | 6 | 0.28 | 0.40 | 0.5 | Hire | $6,510 |
| EVA | Pharmacist | Jul 2027 | Dec 2027 | 6 | 0.18 | 0.22 | 0.5 | Hire | $10,212 |
| DUN | Lab Technician | Aug 2027 | Nov 2027 | 4 | 0.12 | 0.14 | 0.5 | Hire | $5,320 |

*First 8 of 10 rows.*

### 19. How much do the hours nobody uses cost us?

*¿Cuánto nos cuestan las horas que nadie usa?*

Payroll does not fall when the work does. Compares what each site pays with what its executed or planned work needs.

**SQL:** cost of unused capacity, union of actuals and plan

```sql
SELECT
    year(c.month) AS year,
    c.site_code,
    round(sum(c.fte_available * k.monthly_cost_usd)) AS payroll_usd,
    round(sum(least(c.fte_required, c.fte_available) * k.monthly_cost_usd)) AS used_usd,
    round(sum(greatest(c.fte_available - c.fte_required, 0) * k.monthly_cost_usd)) AS idle_usd,
    round(100.0 * sum(greatest(c.fte_available - c.fte_required, 0) * k.monthly_cost_usd) / sum(c.fte_available * k.monthly_cost_usd), 1) AS idle_pct
FROM mart.capacity_month AS c
JOIN role_cost AS k ON k.site_code = c.site_code AND k.role_id = c.role_id AND c.month BETWEEN k.valid_from AND k.valid_to
WHERE c.series IN ('Actual', 'Conservative') AND c.fte_available IS NOT NULL AND year(c.month) BETWEEN 2024 AND 2027
GROUP BY ALL
ORDER BY year, c.site_code;
```

| year | site_code | payroll_usd | used_usd | idle_usd | idle_pct |
|---:|---|---:|---:|---:|---:|
| 2024 | ALB | $1,272,339 | $1,069,506 | $202,833 | 15.9% |
| 2024 | BRS | $477,486 | $427,473 | $50,013 | 10.5% |
| 2024 | CMB | $200,666 | $154,434 | $46,231 | 23.0% |
| 2024 | DUN | $388,608 | $198,620 | $189,988 | 48.9% |
| 2025 | ALB | $1,488,764 | $1,205,999 | $282,764 | 19.0% |
| 2025 | BRS | $740,670 | $505,726 | $234,944 | 31.7% |
| 2025 | CMB | $253,070 | $156,428 | $96,641 | 38.2% |
| 2025 | DUN | $160,496 | $33,955 | $126,540 | 78.8% |

*First 8 of 17 rows.*

### 20. Was it a weak month, or just a short one?

*¿Fue un mes flojo o solo un mes corto?*

December and Holy Week have fewer working days. Work per business day separates the calendar from the performance.

**SQL:** normalization by business days, indexed series

```sql
WITH monthly AS (
    SELECT
        m.month,
        sum(m.quantity) AS activities,
        sum((m.quantity / d.business_days)::DECIMAL(9, 2)) AS per_day
    FROM mart.activity_month AS m
    JOIN mart.business_days AS d ON d.site_code = m.site_code AND d.month = m.month
    WHERE m.series = 'Actual' AND m.month >= DATE '2025-01-01'
    GROUP BY ALL
),
long AS (
    UNPIVOT monthly ON activities AS "Total of the month", per_day AS "Per business day" INTO NAME measure VALUE amount
)
SELECT
    month,
    measure,
    round(amount) AS amount,
    round(100.0 * amount / avg(amount) OVER (PARTITION BY measure), 1) AS index
FROM long
ORDER BY measure, month;
```

| month | measure | amount | index |
|---|---|---:|---:|
| Jan 2025 | Per business day | 1,109 | 115.5 |
| Feb 2025 | Per business day | 1,141 | 118.9 |
| Mar 2025 | Per business day | 1,188 | 123.7 |
| Apr 2025 | Per business day | 1,176 | 122.5 |
| May 2025 | Per business day | 1,126 | 117.3 |
| Jun 2025 | Per business day | 1,125 | 117.2 |
| Jul 2025 | Per business day | 1,068 | 111.3 |
| Aug 2025 | Per business day | 1,013 | 105.5 |

*First 8 of 46 rows.*

## Planning

### 21. How good are our plans?

*¿Qué tan buenos son nuestros planes?*

Scores every published plan against what happened. A positive bias means the plan promised more than we did.

**SQL:** WAPE and bias, versioned plans

```sql
WITH errors AS (
    SELECT
        version_id,
        CASE WHEN months_ahead <= 3 THEN '1-3 months ahead' WHEN months_ahead <= 6 THEN '4-6 months ahead' ELSE '7+ months ahead' END AS horizon,
        month, site_code, study_code,
        sum(planned_quantity) AS planned,
        sum(actual_quantity) AS actual
    FROM mart.plan_vs_actual
    JOIN plan_version AS v USING (version_id)
    WHERE v.version_type <> 'Backtest' AND scenario = 'Conservative' AND activity_type <> 'Data query'
    GROUP BY ALL
)
SELECT
    version_id,
    horizon,
    count(DISTINCT month) AS months,
    round(sum(planned)) AS planned,
    round(sum(actual)) AS actual,
    round(100.0 * sum(abs(planned - actual)) / sum(actual), 1) AS wape_pct,
    round(100.0 * (sum(planned) - sum(actual)) / sum(actual), 1) AS bias_pct
FROM errors
GROUP BY ALL
ORDER BY version_id, horizon;
```

| version_id | horizon | months | planned | actual | wape_pct | bias_pct |
|---|---|---:|---:|---:|---:|---:|
| BUD-2025 | 1-3 months ahead | 2 | 49,094 | 44,828 | 10.0% | 9.5% |
| BUD-2025 | 4-6 months ahead | 3 | 74,801 | 69,120 | 8.4% | 8.2% |
| BUD-2025 | 7+ months ahead | 7 | 171,289 | 146,266 | 18.8% | 17.1% |
| BUD-2026 | 1-3 months ahead | 2 | 40,712 | 35,589 | 14.4% | 14.4% |
| BUD-2026 | 4-6 months ahead | 3 | 60,137 | 52,345 | 15.6% | 14.9% |
| BUD-2026 | 7+ months ahead | 6 | 118,083 | 96,115 | 23.4% | 22.9% |
| RF-2026-03 | 1-3 months ahead | 3 | 57,385 | 50,714 | 13.8% | 13.2% |
| RF-2026-03 | 4-6 months ahead | 3 | 58,655 | 48,755 | 20.7% | 20.3% |

*First 8 of 12 rows.*

### 22. Which studies keep promising to catch up?

*¿Qué estudios siguen prometiendo que se van a poner al día?*

Every reforecast pushed the missing subjects into the months that were left. The pace needed kept growing while the real one did not move.

**SQL:** as-of comparison of plan versions

```sql
WITH windows AS (
    SELECT v.version_id, v.published_on, v.first_month, least(v.last_month, cfg.cutoff_month) AS last_month
    FROM plan_version AS v
    CROSS JOIN settings AS cfg
    WHERE v.first_month <= cfg.cutoff_month AND v.version_type <> 'Backtest'
),
pace AS (
    SELECT
        w.version_id,
        p.study_code,
        sum(p.planned_quantity) / count(DISTINCT p.month) AS planned,
        sum(p.actual_quantity) / count(DISTINCT p.month) AS really_enrolled
    FROM windows AS w
    JOIN mart.plan_vs_actual AS p ON p.version_id = w.version_id AND p.scenario = 'Conservative'
    JOIN activity AS act ON act.activity_id = p.activity_id AND act.milestone = 'First Activity'
    WHERE p.study_code = 'LUMEN-118'
    GROUP BY ALL
)
SELECT version_id, study_code, pace, round(subjects_per_month, 1) AS subjects_per_month
FROM pace
CROSS JOIN LATERAL (VALUES ('Planned pace', planned), ('Real pace', really_enrolled)) AS v (pace, subjects_per_month)
ORDER BY version_id, pace;
```

| version_id | study_code | pace | subjects_per_month |
|---|---|---|---:|
| BUD-2025 | LUMEN-118 | Planned pace | 81.6 |
| BUD-2025 | LUMEN-118 | Real pace | 59.3 |
| BUD-2026 | LUMEN-118 | Planned pace | 101.5 |
| BUD-2026 | LUMEN-118 | Real pace | 61.4 |
| RF-2026-03 | LUMEN-118 | Planned pace | 114.6 |
| RF-2026-03 | LUMEN-118 | Real pace | 61.9 |
| RF-2026-06 | LUMEN-118 | Planned pace | 132.9 |
| RF-2026-06 | LUMEN-118 | Real pace | 63.8 |

*First 8 of 10 rows.*

### 23. Would the new planning method have worked last year?

*¿El nuevo método de planeación habría funcionado el año pasado?*

Before trusting the run rate for 2027, the 2026 budget was made again with it, using only what was known in November 2025. A method earns its place with a test, not with an opinion.

**SQL:** backtesting, two plans against the same actuals

```sql
WITH errors AS (
    SELECT
        v.enrollment_method AS method,
        p.study_code,
        p.site_code,
        p.month,
        sum(p.planned_quantity) AS planned,
        sum(p.actual_quantity) AS actual
    FROM mart.plan_vs_actual AS p
    JOIN plan_version AS v ON v.version_id = p.version_id
    WHERE p.version_id IN ('BUD-2026', 'BT-2026') AND p.scenario = 'Conservative' AND p.activity_type <> 'Data query'
    GROUP BY ALL
)
SELECT
    coalesce(study_code, 'All studies') AS study_code,
    method,
    round(sum(planned)) AS planned,
    round(sum(actual)) AS actual,
    round(100.0 * sum(abs(planned - actual)) / sum(actual), 1) AS wape_pct,
    round(100.0 * (sum(planned) - sum(actual)) / sum(actual), 1) AS bias_pct
FROM errors
GROUP BY GROUPING SETS ((method, study_code), (method))
HAVING sum(actual) > 0
ORDER BY grouping(study_code) DESC, study_code, method;
```

| study_code | method | planned | actual | wape_pct | bias_pct |
|---|---|---:|---:|---:|---:|
| All studies | Contract pace | 218,931 | 184,049 | 19.4% | 19.0% |
| All studies | Run rate | 193,064 | 184,049 | 5.5% | 4.9% |
| ATLAS-301 | Contract pace | 78,791 | 69,111 | 14.0% | 14.0% |
| ATLAS-301 | Run rate | 73,310 | 69,111 | 6.1% | 6.1% |
| CORAL-205 | Contract pace | 31,122 | 23,720 | 31.2% | 31.2% |
| CORAL-205 | Run rate | 25,917 | 23,720 | 9.3% | 9.3% |
| EMBER-404 | Contract pace | 31,852 | 30,996 | 4.1% | 2.8% |
| EMBER-404 | Run rate | 31,852 | 30,996 | 4.1% | 2.8% |

*First 8 of 12 rows.*

### 24. What happens if nobody removes a cancelled study from the plan?

*¿Qué pasa si nadie saca del plan un estudio cancelado?*

One study was cancelled in October and stayed in the optimistic scenario. The marts exclude it; this query measures what it would have inflated.

**SQL:** data-quality impact in money, left join on validity dates

```sql
SELECT
    p.scenario,
    round(sum(p.quantity * k.price_usd) FILTER (WHERE st.status <> 'Cancelled')) AS budget_usd,
    round(coalesce(sum(p.quantity * k.price_usd) FILTER (WHERE st.status = 'Cancelled'), 0)) AS cancelled_usd,
    round(100.0 * coalesce(sum(p.quantity * k.price_usd) FILTER (WHERE st.status = 'Cancelled'), 0)
        / sum(p.quantity * k.price_usd) FILTER (WHERE st.status <> 'Cancelled'), 1) AS overstated_pct,
    string_agg(DISTINCT st.study_code, ', ') FILTER (WHERE st.status = 'Cancelled') AS cancelled_studies
FROM plan_activity AS p
JOIN plan_version AS v ON v.version_id = p.version_id AND v.is_current
JOIN activity AS act ON act.activity_id = p.activity_id
JOIN study AS st ON st.study_code = act.study_code
JOIN scenario AS c ON c.scenario = p.scenario
LEFT JOIN activity_price AS k
    ON k.activity_id = p.activity_id AND k.site_code = p.site_code AND p.month BETWEEN k.valid_from AND k.valid_to
WHERE year(p.month) = 2027
GROUP BY p.scenario, c.sort_order
ORDER BY c.sort_order;
```

| scenario | budget_usd | cancelled_usd | overstated_pct | cancelled_studies |
|---|---:|---:|---:|---|
| Pessimistic | $6,411,623 | $0 | 0.0% | – |
| Conservative | $7,973,513 | $0 | 0.0% | – |
| Optimistic | $8,568,883 | $504,613 | 5.9% | GLACIER-150 |

### 25. What makes the difference between the pessimistic and the optimistic 2027?

*¿Qué explica la diferencia entre el 2027 pesimista y el optimista?*

A range is only useful when you know what moves it. It tells which study deserves a weekly follow-up.

**SQL:** pivot with filtered aggregates, contribution to a range

```sql
SELECT
    study_code,
    study_status,
    round(sum(revenue_usd) FILTER (WHERE series = 'Pessimistic')) AS pessimistic_usd,
    round(sum(revenue_usd) FILTER (WHERE series = 'Conservative')) AS conservative_usd,
    round(sum(revenue_usd) FILTER (WHERE series = 'Optimistic')) AS optimistic_usd,
    round(sum(revenue_usd) FILTER (WHERE series = 'Optimistic') - sum(revenue_usd) FILTER (WHERE series = 'Pessimistic')) AS swing_usd,
    round(100.0 * swing_usd / sum(swing_usd) OVER (), 1) AS swing_share_pct
FROM mart.pnl_month
WHERE series <> 'Actual' AND year(month) = 2027
GROUP BY study_code, study_status
ORDER BY swing_usd DESC, study_code;
```

| study_code | study_status | pessimistic_usd | conservative_usd | optimistic_usd | swing_usd | swing_share_pct |
|---|---|---:|---:|---:|---:|---:|
| FJORD-220 | Pipeline | $908,410 | $1,721,095 | $1,904,524 | $996,114 | 46.2% |
| LUMEN-118 | Backlog | $1,866,999 | $2,148,577 | $2,401,822 | $534,824 | 24.8% |
| JUNIPER-500 | Pipeline | $196,926 | $490,934 | $542,305 | $345,380 | 16.0% |
| CORAL-205 | Backlog | $1,547,927 | $1,683,869 | $1,770,218 | $222,291 | 10.3% |
| ATLAS-301 | Backlog | $1,751,419 | $1,775,245 | $1,786,219 | $34,800 | 1.6% |
| HARBOR-330 | Backlog | $104,520 | $115,836 | $124,048 | $19,528 | 0.9% |
| EMBER-404 | Backlog | $35,424 | $37,958 | $39,747 | $4,323 | 0.2% |

### 26. How long does the work we already have last?

*¿Hasta cuándo alcanza el trabajo que ya tenemos?*

A research site lives on its order book. This is how much the commercial team has to sell, and for which year, to keep the size of 2026.

**SQL:** actuals and plan in one series, comparison with a base year

```sql
WITH yearly AS (
    SELECT
        year(p.month) AS year,
        CASE WHEN p.series = 'Actual' THEN 'Executed' ELSE p.study_status END AS source,
        sum(p.revenue_usd) AS revenue
    FROM mart.pnl_month AS p
    WHERE p.series IN ('Actual', 'Conservative')
    GROUP BY ALL
),
totals AS (
    SELECT year, sum(revenue) AS total, max(sum(revenue)) FILTER (WHERE year = 2026) OVER () AS base
    FROM yearly
    GROUP BY year
)
SELECT
    y.year,
    y.source,
    round(y.revenue) AS revenue_usd,
    round(t.total) AS year_total_usd,
    round(100.0 * (t.total / t.base - 1), 1) AS vs_2026_pct,
    CASE WHEN y.year > 2026 THEN round(t.base - t.total) END AS to_sell_usd
FROM yearly AS y
JOIN totals AS t ON t.year = y.year
ORDER BY y.year, y.source DESC;
```

| year | source | revenue_usd | year_total_usd | vs_2026_pct | to_sell_usd |
|---:|---|---:|---:|---:|---:|
| 2021 | Executed | $722,095 | $722,095 | -92.2% | – |
| 2022 | Executed | $687,829 | $687,829 | -92.6% | – |
| 2023 | Executed | $6,657,838 | $6,657,838 | -28.2% | – |
| 2024 | Executed | $10,312,844 | $10,312,844 | 11.1% | – |
| 2025 | Executed | $10,465,899 | $10,465,899 | 12.8% | – |
| 2026 | Executed | $8,648,329 | $9,279,095 | 0.0% | – |
| 2026 | Backlog | $630,765 | $9,279,095 | 0.0% | – |
| 2027 | Pipeline | $2,212,029 | $7,973,513 | -14.1% | $1,305,581 |

*First 8 of 15 rows.*
