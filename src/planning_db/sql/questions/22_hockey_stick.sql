/*
area: Planning
title_en: Which studies keep promising to catch up?
title_es: ¿Qué estudios siguen prometiendo que se van a poner al día?
why_en: Every reforecast pushed the missing subjects into the months that were left. The pace needed kept growing while the real one did not move.
why_es: Cada reproyección empujó los sujetos faltantes a los meses que quedaban. El ritmo necesario creció y el real no se movió.
shows: as-of comparison of plan versions
chart: grouped x=version_id y=subjects_per_month color=pace
*/
WITH windows AS (
    SELECT v.version_id, v.published_on, v.first_month, least(v.last_month, cfg.cutoff_month) AS last_month
    FROM plan_version AS v
    CROSS JOIN settings AS cfg
    WHERE v.first_month <= cfg.cutoff_month AND v.version_type <> 'Backtest'
),
pace AS (
    SELECT
        w.version_id,
        p.study_code,
        sum(p.planned_quantity) / count(DISTINCT p.month) AS planned,
        sum(p.actual_quantity) / count(DISTINCT p.month) AS really_enrolled
    FROM windows AS w
    JOIN mart.plan_vs_actual AS p ON p.version_id = w.version_id AND p.scenario = 'Conservative'
    JOIN activity AS act ON act.activity_id = p.activity_id AND act.milestone = 'First Activity'
    WHERE p.study_code = 'LUMEN-118'
    GROUP BY ALL
)
SELECT version_id, study_code, pace, round(subjects_per_month, 1) AS subjects_per_month
FROM pace
CROSS JOIN LATERAL (VALUES ('Planned pace', planned), ('Real pace', really_enrolled)) AS v (pace, subjects_per_month)
ORDER BY version_id, pace;
