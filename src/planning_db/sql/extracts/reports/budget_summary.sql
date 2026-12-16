-- One row per year or scenario: 2025, the 2026 estimate (executed + December planned) and 2027.
WITH periods AS (
    SELECT 'Actual' AS series, 2025 AS year, 'Actual 2025' AS label
    UNION ALL
    SELECT unnest(['Actual', 'Conservative']), 2026, 'Estimate 2026'
    UNION ALL
    SELECT scenario, 2027, scenario FROM scenario
),
people AS (
    SELECT p.label, sum(c.fte_required) / count(DISTINCT c.month) AS people
    FROM mart.capacity_month AS c
    JOIN periods AS p ON p.series = c.series AND p.year = year(c.month)
    GROUP BY p.label
)
SELECT
    p.label,
    sum(m.quantity) AS quantity,
    sum(m.revenue_usd) AS revenue_usd,
    sum(m.variable_cost_usd) AS variable_cost_usd,
    sum(m.labor_usd) AS labor_usd,
    sum(m.margin_usd) AS margin_usd,
    100 * sum(m.margin_usd) / sum(m.revenue_usd) AS margin_pct,
    any_value(people.people) AS people
FROM mart.pnl_month AS m
JOIN periods AS p ON p.series = m.series AND p.year = year(m.month)
JOIN people ON people.label = p.label
GROUP BY p.label
