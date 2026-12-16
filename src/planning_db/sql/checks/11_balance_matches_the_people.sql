/*
title_en: The closing balance equals the people who are still in the study
title_es: El cierre del balance es igual a las personas que siguen en el estudio
severity: error
*/
WITH balance AS (
    SELECT b.site_code, b.study_code, b.closing
    FROM mart.subject_balance AS b
    JOIN settings AS cfg ON b.month = cfg.cutoff_month
),
people AS (
    SELECT t.site_code, t.study_code, count(*) AS active
    FROM mart.subject_timeline AS t
    CROSS JOIN settings AS cfg
    WHERE t.entry_month <= cfg.cutoff_month AND (t.exit_month IS NULL OR t.exit_month > cfg.cutoff_month)
    GROUP BY ALL
)
SELECT b.site_code, b.study_code, b.closing, coalesce(p.active, 0) AS active
FROM balance AS b
LEFT JOIN people AS p USING (site_code, study_code)
WHERE b.closing <> coalesce(p.active, 0);
