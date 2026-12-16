/*
title_en: Every registered person has at least one appointment
title_es: Toda persona registrada tiene al menos una cita
severity: error
*/
SELECT s.subject_id
FROM subject AS s
WHERE NOT EXISTS (SELECT 1 FROM appointment AS a WHERE a.subject_id = s.subject_id);
