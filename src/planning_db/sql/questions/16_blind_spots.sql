/*
area: Money
title_en: What work did we do that nobody priced or timed?
title_es: ¿Qué trabajo hicimos que nadie valorizó o nadie midió?
why_en: A missing price is revenue that never gets invoiced; a missing time standard is work that no staffing plan can see. The estimate uses similar activities of the same site.
why_es: Un precio faltante es ingreso que nunca se factura; un tiempo faltante es trabajo que ningún plan de personal ve. El estimado usa actividades parecidas del mismo centro.
shows: anti-joins, imputation from peers
chart: none
*/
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
