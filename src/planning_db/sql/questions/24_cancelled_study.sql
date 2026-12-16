/*
area: Planning
title_en: What happens if nobody removes a cancelled study from the plan?
title_es: ¿Qué pasa si nadie saca del plan un estudio cancelado?
why_en: One study was cancelled in October and stayed in the optimistic scenario. The marts exclude it; this query measures what it would have inflated.
why_es: Un estudio se canceló en octubre y siguió en el escenario optimista. Las vistas lo excluyen; esta consulta mide cuánto habría inflado.
shows: data-quality impact in money, left join on validity dates
chart: none
*/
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
