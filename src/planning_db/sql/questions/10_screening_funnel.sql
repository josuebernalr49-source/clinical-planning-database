/*
area: Subjects
title_en: How many people do we call to enroll one subject?
title_es: ¿A cuántas personas llamamos para enrolar a un sujeto?
why_en: The call center and the screening visits are paid for everyone, not only for those who enroll. The funnel gives the real cost of one enrollment.
why_es: El centro de llamadas y las visitas de selección se pagan por todos, no solo por quienes ingresan. El embudo da el costo real de un enrolamiento.
shows: funnel analysis, semi-join with EXISTS
chart: hbar x=calls_per_enrolled y=study_code
*/
WITH people AS (
    SELECT
        s.study_code,
        st.counts_as_active AS enrolled,
        EXISTS (
            SELECT 1
            FROM mart.executed_activity AS e
            WHERE e.subject_id = s.subject_id AND e.activity_name = 'Screening'
        ) AS screened
    FROM subject AS s
    JOIN subject_state AS st ON st.state = s.state
    WHERE s.mother_subject_id IS NULL  -- infants are never called
)
SELECT
    study_code,
    count(*) AS called,
    count(*) FILTER (WHERE screened) AS screened,
    count(*) FILTER (WHERE enrolled) AS enrolled,
    round(100.0 * count(*) FILTER (WHERE screened AND NOT enrolled) / nullif(count(*) FILTER (WHERE screened), 0), 1) AS screen_failure_pct,
    round(count(*) / count(*) FILTER (WHERE enrolled), 2) AS calls_per_enrolled
FROM people
GROUP BY study_code
ORDER BY calls_per_enrolled DESC, study_code;
