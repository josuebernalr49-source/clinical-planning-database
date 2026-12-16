/*
area: Money
title_en: Does the same work still leave the same margin?
title_es: ¿El mismo trabajo sigue dejando el mismo margen?
why_en: Reprices the real work of 2026 with the prices and costs of every year. Volume cannot hide the trend, because the basket never changes.
why_es: Valora el trabajo real de 2026 con los precios y costos de cada año. El volumen no puede esconder la tendencia, porque la canasta no cambia.
shows: constant-basket index, repricing with range joins
chart: line x=year y=margin_pct
*/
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
