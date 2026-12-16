/*
area: Money
title_en: Which studies make money? 2026 up to the last complete month
title_es: ¿Qué estudios dejan dinero? 2026 hasta el último mes completo
why_en: The busiest study is not the most profitable one. Margin per hour tells where an extra hour of the team is worth more.
why_es: El estudio con más trabajo no es el más rentable. El margen por hora dice dónde vale más una hora extra del equipo.
shows: contribution margin, ratio of sums
chart: hbar x=margin_per_hour_usd y=study_code
*/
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
