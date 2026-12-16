/*
title_en: Nobody leaves a study before entering it
title_es: Nadie sale de un estudio antes de entrar
severity: error
*/
SELECT subject_id, entry_on, exit_on
FROM mart.subject_timeline
WHERE exit_on < entry_on;
