/*
title_en: Executed activities without a price (revenue nobody invoices)
title_es: Actividades ejecutadas sin precio (ingreso que nadie factura)
severity: warning
*/
SELECT act.study_code, act.activity_name, m.site_code, sum(m.quantity) AS executed
FROM mart.activity_month AS m
JOIN activity AS act ON act.activity_id = m.activity_id
WHERE m.series = 'Actual' AND m.revenue_usd IS NULL
GROUP BY ALL;
