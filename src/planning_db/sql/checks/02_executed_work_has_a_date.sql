/*
title_en: An appointment has an execution date if, and only if, its status says it was executed
title_es: Una cita tiene fecha de ejecución si, y solo si, su estado dice que se ejecutó
severity: error
*/
SELECT a.appointment_id, a.status, a.performed_on
FROM appointment AS a
JOIN appointment_status AS s ON s.status = a.status
WHERE s.is_executed <> (a.performed_on IS NOT NULL);
