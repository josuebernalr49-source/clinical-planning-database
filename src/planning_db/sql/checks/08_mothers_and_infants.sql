/*
title_en: An infant shares study, site and ID with the mother
title_es: El lactante comparte estudio, centro y código con la madre
severity: error
*/
SELECT i.subject_id, i.mother_subject_id
FROM subject AS i
JOIN subject AS m ON m.subject_id = i.mother_subject_id
WHERE i.study_code <> m.study_code OR i.site_code <> m.site_code OR i.subject_id <> m.subject_id || '-I';
