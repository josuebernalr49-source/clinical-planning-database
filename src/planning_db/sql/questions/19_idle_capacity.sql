/*
area: Staffing
title_en: How much do the hours nobody uses cost us?
title_es: ¿Cuánto nos cuestan las horas que nadie usa?
why_en: Payroll does not fall when the work does. Compares what each site pays with what its executed or planned work needs.
why_es: La nómina no baja cuando baja el trabajo. Compara lo que paga cada centro con lo que necesita su trabajo ejecutado o planeado.
shows: cost of unused capacity, union of actuals and plan
chart: stacked x=year y=idle_usd color=site_code
*/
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
