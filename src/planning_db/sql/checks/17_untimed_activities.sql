/*
title_en: Executed activities without a time standard (work no staffing plan can see)
title_es: Actividades ejecutadas sin tiempo estándar (trabajo que ningún plan de personal ve)
severity: warning
*/
SELECT act.study_code, act.activity_name, m.site_code, sum(m.quantity) AS executed
FROM mart.activity_month AS m
JOIN activity AS act ON act.activity_id = m.activity_id
WHERE m.series = 'Actual' AND m.hours IS NULL
GROUP BY ALL;
