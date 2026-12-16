/*
title_en: There is one plan in force, and no plan has months outside its own window
title_es: Hay un solo plan vigente y ningún plan tiene meses fuera de su ventana
severity: error
*/
SELECT p.version_id, p.month::VARCHAR AS problem
FROM plan_activity AS p
JOIN plan_version AS v ON v.version_id = p.version_id
WHERE p.month NOT BETWEEN v.first_month AND v.last_month
UNION ALL
SELECT string_agg(version_id, ', '), 'versions in force: ' || count(*)
FROM plan_version
WHERE is_current
HAVING count(*) <> 1;
