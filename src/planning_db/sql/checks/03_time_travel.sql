/*
title_en: Nothing was executed after the extraction, and nothing in the agenda is in the past
title_es: Nada se ejecutó después de la extracción y nada de la agenda está en el pasado
severity: error
*/
SELECT a.appointment_id, a.status, a.scheduled_on, a.performed_on
FROM appointment AS a
JOIN appointment_status AS s ON s.status = a.status
CROSS JOIN settings AS cfg
WHERE a.performed_on >= cfg.as_of_date
   OR a.crf_entered_on >= cfg.as_of_date
   OR (s.is_future AND a.scheduled_on < cfg.as_of_date);
