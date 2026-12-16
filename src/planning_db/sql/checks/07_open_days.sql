/*
title_en: Nobody worked on a day when the site was closed
title_es: Nadie trabajó un día en que el centro estaba cerrado
severity: error
*/
SELECT a.appointment_id, l.site_code, a.performed_on, c.note
FROM appointment AS a
JOIN location AS l ON l.location_id = a.location_id
JOIN calendar AS c ON c.site_code = l.site_code AND c.calendar_date = a.performed_on
WHERE NOT c.is_business_day;
