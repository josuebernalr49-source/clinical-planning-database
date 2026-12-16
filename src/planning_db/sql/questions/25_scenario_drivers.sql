/*
area: Planning
title_en: What makes the difference between the pessimistic and the optimistic 2027?
title_es: ¿Qué explica la diferencia entre el 2027 pesimista y el optimista?
why_en: A range is only useful when you know what moves it. It tells which study deserves a weekly follow-up.
why_es: Un rango solo sirve si se sabe qué lo mueve. Dice qué estudio merece seguimiento semanal.
shows: pivot with filtered aggregates, contribution to a range
chart: hbar x=swing_usd y=study_code
*/
SELECT
    study_code,
    study_status,
    round(sum(revenue_usd) FILTER (WHERE series = 'Pessimistic')) AS pessimistic_usd,
    round(sum(revenue_usd) FILTER (WHERE series = 'Conservative')) AS conservative_usd,
    round(sum(revenue_usd) FILTER (WHERE series = 'Optimistic')) AS optimistic_usd,
    round(sum(revenue_usd) FILTER (WHERE series = 'Optimistic') - sum(revenue_usd) FILTER (WHERE series = 'Pessimistic')) AS swing_usd,
    round(100.0 * swing_usd / sum(swing_usd) OVER (), 1) AS swing_share_pct
FROM mart.pnl_month
WHERE series <> 'Actual' AND year(month) = 2027
GROUP BY study_code, study_status
ORDER BY swing_usd DESC, study_code;
