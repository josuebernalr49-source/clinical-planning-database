/*
area: Operations
title_en: How much of the 2026 budget did each study execute?
title_es: ¿Qué parte del presupuesto 2026 ejecutó cada estudio?
why_en: Shows where the year was lost. Data queries are left out because the budget never includes them.
why_es: Muestra dónde se perdió el año. Las consultas de datos quedan fuera porque el presupuesto nunca las incluye.
shows: plan versions, conditional aggregation
chart: hbar x=achieved_pct y=study_code
*/
SELECT
    study_code,
    round(sum(planned_quantity)) AS planned,
    round(sum(actual_quantity)) AS executed,
    round(sum(actual_quantity) - sum(planned_quantity)) AS difference,
    round(100.0 * sum(actual_quantity) / nullif(sum(planned_quantity), 0), 1) AS achieved_pct
FROM mart.plan_vs_actual
WHERE version_id = 'BUD-2026' AND scenario = 'Conservative' AND activity_type <> 'Data query'
GROUP BY study_code
ORDER BY achieved_pct, study_code;
