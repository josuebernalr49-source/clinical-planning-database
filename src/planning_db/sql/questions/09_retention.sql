/*
area: Subjects
title_en: How long do subjects stay? Younger against older adults in ATLAS-301
title_es: ¿Cuánto permanecen los sujetos? Adultos jóvenes y mayores en ATLAS-301
why_en: Counting the drop-outs alone understates the problem: people who enrolled last month had no time to leave. The Kaplan-Meier estimate handles them.
why_es: Contar solo los abandonos se queda corto: quien ingresó el mes pasado no ha tenido tiempo de irse. El estimador de Kaplan-Meier lo corrige.
shows: survival analysis in SQL, product of a window as exp(sum(ln))
chart: line x=month_number y=still_in_study_pct color=cohort
*/
WITH followed AS (
    SELECT
        t.cohort,
        t.state = 'Withdrawn' AS left_study,
        floor((coalesce(t.exit_on, cfg.as_of_date) - t.entry_on) / 30.4375)::INTEGER AS months_followed
    FROM mart.subject_timeline AS t
    CROSS JOIN settings AS cfg
    WHERE t.study_code = 'ATLAS-301'
),
at_risk AS (
    SELECT
        f.cohort,
        n.month_number,
        count(*) FILTER (WHERE f.months_followed >= n.month_number) AS subjects,
        count(*) FILTER (WHERE f.months_followed = n.month_number AND f.left_study) AS drop_outs
    FROM followed AS f
    CROSS JOIN (SELECT unnest(range(0, 12)) AS month_number) AS n
    GROUP BY ALL
)
SELECT
    cohort,
    month_number,
    subjects,
    drop_outs,
    round(100.0 * exp(sum(ln(1.0 - drop_outs / subjects)) OVER (PARTITION BY cohort ORDER BY month_number)), 1) AS still_in_study_pct
FROM at_risk
ORDER BY cohort, month_number;
