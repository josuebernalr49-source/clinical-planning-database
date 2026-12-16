/*
area: Operations
title_en: On which days and at which sites do people miss their visits?
title_es: ¿Qué días y en qué centros falta la gente a sus visitas?
why_en: A missed visit leaves a nurse waiting and pushes the calendar. Knowing the pattern tells where to overbook or call the day before.
why_es: Una visita perdida deja a una enfermera esperando y corre el calendario. Conocer el patrón dice dónde sobreagendar o llamar el día anterior.
shows: rates from an event log, weekday analysis
chart: heatmap x=weekday y=site_code value=no_show_pct
*/
SELECT
    l.site_code,
    isodow(a.scheduled_on) AS day_number,
    dayname(a.scheduled_on) AS weekday,
    count(*) AS booked,
    count(*) FILTER (WHERE a.status = 'No show') AS missed,
    round(100.0 * count(*) FILTER (WHERE a.status = 'No show') / count(*), 1) AS no_show_pct
FROM appointment AS a
JOIN activity AS act ON act.activity_id = a.activity_id
JOIN location AS l ON l.location_id = a.location_id
CROSS JOIN settings AS cfg
WHERE a.scheduled_on < cfg.as_of_date
  AND act.activity_type = 'Scheduled visit'
  AND act.day_offset > 0  -- follow-up visits
GROUP BY ALL
ORDER BY l.site_code, day_number;
