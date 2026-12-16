/*
title_en: Opening + entries - exits = closing, and every opening is the previous closing
title_es: Apertura + ingresos - salidas = cierre, y cada apertura es el cierre anterior
severity: error
*/
SELECT *
FROM (
    SELECT *, lag(closing, 1, 0) OVER (PARTITION BY site_code, study_code ORDER BY month) AS previous_closing
    FROM mart.subject_balance
)
WHERE opening + entries - exits <> closing OR opening <> previous_closing OR closing < 0;
