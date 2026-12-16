/*
title_en: Appointments happen at a location of the subject's site
title_es: Las citas ocurren en una sede del centro del sujeto
severity: error
*/
SELECT a.appointment_id, s.site_code, l.site_code AS location_site
FROM appointment AS a
JOIN subject AS s ON s.subject_id = a.subject_id
JOIN location AS l ON l.location_id = a.location_id
WHERE l.site_code <> s.site_code;
