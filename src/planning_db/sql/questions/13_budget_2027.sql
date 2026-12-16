/*
area: Money
title_en: What does the 2027 budget look like in each scenario?
title_es: ¿Cómo queda el presupuesto 2027 en cada escenario?
why_en: Splits the money already signed (backlog) from the money that depends on studies that have not started (pipeline).
why_es: Separa el dinero ya contratado (backlog) del que depende de estudios que no han empezado (pipeline).
shows: scenario comparison, share of a total
chart: stacked x=scenario y=revenue_usd color=study_status
*/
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
