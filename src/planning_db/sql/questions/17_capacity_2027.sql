/*
area: Staffing
title_en: Where will people be missing, and where will they be idle in 2027?
title_es: ¿Dónde faltará gente y dónde sobrará en 2027?
why_en: The network total hides the problem: one site can have idle people while another one cannot open. Positive = people missing.
why_es: El total de la red esconde el problema: un centro puede tener gente libre mientras otro no puede abrir. Positivo = falta gente.
shows: capacity against demand, business-day calendars
chart: heatmap x=month y=site_code value=fte_gap palette=diverging
*/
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
