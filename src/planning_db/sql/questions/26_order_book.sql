/*
area: Planning
title_en: How long does the work we already have last?
title_es: ¿Hasta cuándo alcanza el trabajo que ya tenemos?
why_en: A research site lives on its order book. This is how much the commercial team has to sell, and for which year, to keep the size of 2026.
why_es: Un centro de investigación vive de su cartera de estudios. Esto es lo que el área comercial debe vender, y para qué año, para conservar el tamaño de 2026.
shows: actuals and plan in one series, comparison with a base year
chart: stacked x=year y=revenue_usd color=source
*/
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
