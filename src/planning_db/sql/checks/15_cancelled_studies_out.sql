/*
title_en: Cancelled studies never reach the marts
title_es: Los estudios cancelados nunca llegan a las vistas
severity: error
*/
SELECT m.series, m.study_code, sum(m.quantity) AS quantity
FROM mart.activity_month AS m
JOIN study AS st ON st.study_code = m.study_code
WHERE st.status = 'Cancelled'
GROUP BY ALL;
