/*
area: Operations
title_en: How many visits happened inside the window the protocol allows?
title_es: ¿Cuántas visitas ocurrieron dentro de la ventana que permite el protocolo?
why_en: A visit outside its window is a protocol deviation. Sponsors look at this before giving a site another study.
why_es: Una visita fuera de ventana es una desviación del protocolo. Los patrocinadores miran esto antes de dar otro estudio a un centro.
shows: quantiles, filtered aggregates
chart: hbar x=inside_pct y=study_code
*/
SELECT
    e.study_code,
    count(*) AS visits,
    round(100.0 * count(*) FILTER (WHERE abs(e.performed_on - e.target_on) <= act.window_days) / count(*), 1) AS inside_pct,
    round(100.0 * count(*) FILTER (WHERE e.target_on - e.performed_on > act.window_days) / count(*), 1) AS too_early_pct,
    round(100.0 * count(*) FILTER (WHERE e.performed_on - e.target_on > act.window_days) / count(*), 1) AS too_late_pct,
    quantile_cont(abs(e.performed_on - e.target_on), 0.9) AS p90_days_off
FROM mart.executed_activity AS e
JOIN activity AS act ON act.activity_id = e.activity_id
WHERE e.target_on IS NOT NULL AND act.window_days > 0 AND e.activity_type = 'Scheduled visit'
GROUP BY e.study_code
ORDER BY inside_pct, e.study_code;
