/*
area: Money
title_en: How much do we depend on our biggest sponsors?
title_es: ¿Cuánto dependemos de los patrocinadores más grandes?
why_en: If one contract stops, how much revenue leaves with it? Compares the real 2026 with the base budget of 2027.
why_es: Si un contrato se detiene, ¿cuánto ingreso se va con él? Compara el 2026 real con el presupuesto base de 2027.
shows: Pareto analysis, cumulative share
chart: grouped x=sponsor_name y=share_pct color=period
*/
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
