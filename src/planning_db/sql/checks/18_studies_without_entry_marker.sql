/*
title_en: Studies whose protocol has no First Activity (the entry falls back to the first contact)
title_es: Estudios cuyo protocolo no tiene First Activity (la entrada usa el primer contacto)
severity: warning
*/
SELECT st.study_code, st.status, count(s.subject_id) AS people
FROM study AS st
JOIN subject AS s ON s.study_code = st.study_code
WHERE st.parent_study IS NULL
  AND NOT EXISTS (SELECT 1 FROM activity AS a WHERE a.study_code = st.study_code AND a.milestone = 'First Activity')
GROUP BY ALL;
