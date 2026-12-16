/*
title_en: People only have activities of their own study or of its sub-studies
title_es: Las personas solo tienen actividades de su estudio o de sus subestudios
severity: error
*/
SELECT a.appointment_id, s.study_code AS subject_study, act.study_code AS activity_study
FROM appointment AS a
JOIN subject AS s ON s.subject_id = a.subject_id
JOIN activity AS act ON act.activity_id = a.activity_id
JOIN study AS st ON st.study_code = act.study_code
WHERE s.study_code <> coalesce(st.parent_study, st.study_code);
