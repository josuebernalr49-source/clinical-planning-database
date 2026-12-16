/*
area: Planning
title_en: Would the new planning method have worked last year?
title_es: ¿El nuevo método de planeación habría funcionado el año pasado?
why_en: Before trusting the run rate for 2027, the 2026 budget was made again with it, using only what was known in November 2025. A method earns its place with a test, not with an opinion.
why_es: Antes de confiar en el ritmo real para 2027, se rehízo con él el presupuesto 2026, usando solo lo que se sabía en noviembre de 2025. Un método se gana su lugar con una prueba, no con una opinión.
shows: backtesting, two plans against the same actuals
chart: grouped x=study_code y=bias_pct color=method
*/
WITH errors AS (
    SELECT
        v.enrollment_method AS method,
        p.study_code,
        p.site_code,
        p.month,
        sum(p.planned_quantity) AS planned,
        sum(p.actual_quantity) AS actual
    FROM mart.plan_vs_actual AS p
    JOIN plan_version AS v ON v.version_id = p.version_id
    WHERE p.version_id IN ('BUD-2026', 'BT-2026') AND p.scenario = 'Conservative' AND p.activity_type <> 'Data query'
    GROUP BY ALL
)
SELECT
    coalesce(study_code, 'All studies') AS study_code,
    method,
    round(sum(planned)) AS planned,
    round(sum(actual)) AS actual,
    round(100.0 * sum(abs(planned - actual)) / sum(actual), 1) AS wape_pct,
    round(100.0 * (sum(planned) - sum(actual)) / sum(actual), 1) AS bias_pct
FROM errors
GROUP BY GROUPING SETS ((method, study_code), (method))
HAVING sum(actual) > 0
ORDER BY grouping(study_code) DESC, study_code, method;
