/*
area: Planning
title_en: How good are our plans?
title_es: ¿Qué tan buenos son nuestros planes?
why_en: Scores every published plan against what happened. A positive bias means the plan promised more than we did.
why_es: Califica cada plan publicado contra lo que pasó. Un sesgo positivo significa que el plan prometió más de lo que hicimos.
shows: WAPE and bias, versioned plans
chart: grouped x=version_id y=wape_pct color=horizon palette=ordinal
*/
WITH errors AS (
    SELECT
        version_id,
        CASE WHEN months_ahead <= 3 THEN '1-3 months ahead' WHEN months_ahead <= 6 THEN '4-6 months ahead' ELSE '7+ months ahead' END AS horizon,
        month, site_code, study_code,
        sum(planned_quantity) AS planned,
        sum(actual_quantity) AS actual
    FROM mart.plan_vs_actual
    JOIN plan_version AS v USING (version_id)
    WHERE v.version_type <> 'Backtest' AND scenario = 'Conservative' AND activity_type <> 'Data query'
    GROUP BY ALL
)
SELECT
    version_id,
    horizon,
    count(DISTINCT month) AS months,
    round(sum(planned)) AS planned,
    round(sum(actual)) AS actual,
    round(100.0 * sum(abs(planned - actual)) / sum(actual), 1) AS wape_pct,
    round(100.0 * (sum(planned) - sum(actual)) / sum(actual), 1) AS bias_pct
FROM errors
GROUP BY ALL
ORDER BY version_id, horizon;
