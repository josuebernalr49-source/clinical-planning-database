/*
area: Operations
title_en: How long does data entry take, and how many forms are pending?
title_es: ¿Cuánto tarda la digitación y cuántos formularios están pendientes?
why_en: Work that is not in the case report form cannot be invoiced or analyzed. The old tail matters more than the total.
why_es: Lo que no está en el formulario (CRF) no se puede facturar ni analizar. Importa más la cola vieja que el total.
shows: medians and percentiles, aging of a backlog
chart: hbar x=older_than_30_days y=site_code
*/
SELECT
    e.site_code,
    median(e.crf_entered_on - e.performed_on) FILTER (WHERE e.performed_on >= cfg.as_of_date - 365) AS median_days,
    quantile_cont(e.crf_entered_on - e.performed_on, 0.9)
        FILTER (WHERE e.performed_on >= cfg.as_of_date - 365) AS p90_days,
    count(*) FILTER (WHERE e.status = 'Closed') AS pending,
    count(*) FILTER (WHERE e.status = 'Closed' AND e.performed_on < cfg.as_of_date - 30) AS older_than_30_days,
    max(cfg.as_of_date - e.performed_on) FILTER (WHERE e.status = 'Closed') AS oldest_days
FROM mart.executed_activity AS e
CROSS JOIN settings AS cfg
WHERE e.activity_type IN ('Scheduled visit', 'Unscheduled visit')
GROUP BY e.site_code
ORDER BY older_than_30_days DESC, e.site_code;
