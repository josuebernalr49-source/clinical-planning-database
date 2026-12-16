/*
area: Subjects
title_en: Which studies will miss their enrollment deadline, and by how much?
title_es: ¿Qué estudios no van a cumplir su fecha de enrolamiento y por cuánto?
why_en: At the pace of the last six months, not at the pace of the contract. It is the question that changed how the 2027 budget was built.
why_es: Al ritmo de los últimos seis meses, no al del contrato. Es la pregunta que cambió la forma de armar el presupuesto 2027.
shows: run rate, date arithmetic
chart: hbar x=months_late y=study_site
*/
WITH enrolled AS (
    SELECT
        t.study_code,
        t.site_code,
        count(*) FILTER (WHERE t.entry_month <= cfg.cutoff_month) AS enrolled,
        count(*) FILTER (WHERE t.entry_month BETWEEN cfg.cutoff_month - INTERVAL 5 MONTH AND cfg.cutoff_month) / 6.0 AS monthly_pace
    FROM mart.subject_timeline AS t
    CROSS JOIN settings AS cfg
    GROUP BY ALL
)
SELECT
    c.study_code || ' / ' || c.site_code AS study_site,
    c.contracted_subjects AS contracted,
    e.enrolled,
    round(100.0 * e.enrolled / c.contracted_subjects, 1) AS enrolled_pct,
    round(e.monthly_pace, 1) AS monthly_pace,
    c.enrollment_closes_on AS contract_closes,
    (cfg.cutoff_month + to_months(ceil((c.contracted_subjects - e.enrolled) / e.monthly_pace)::INTEGER))::DATE AS projected_month,
    greatest(datediff('month', c.enrollment_closes_on, projected_month), 0) AS months_late
FROM study_site AS c
JOIN study AS st ON st.study_code = c.study_code AND st.status = 'Backlog' AND st.parent_study IS NULL
JOIN enrolled AS e ON e.study_code = c.study_code AND e.site_code = c.site_code
CROSS JOIN settings AS cfg
WHERE c.enrollment_closes_on > cfg.cutoff_month AND e.enrolled < c.contracted_subjects
ORDER BY months_late DESC, study_site;
