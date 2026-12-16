/*
area: Subjects
title_en: How many different subjects were active in each year?
title_es: ¿Cuántos sujetos distintos estuvieron activos en cada año?
why_en: A subject active from February to April costs money that year even though December no longer shows them. Opening + entries counts each person once.
why_es: Un sujeto activo de febrero a abril cuesta dinero ese año aunque en diciembre ya no aparezca. Apertura + ingresos cuenta a cada persona una sola vez.
shows: semi-additive measures, filtered sums
chart: stacked x=year y=active_in_year color=study_code
*/
SELECT
    year(month) AS year,
    study_code,
    coalesce(sum(opening) FILTER (WHERE month(month) = 1), 0) AS opening,
    sum(entries) AS entries,
    sum(exits) AS exits,
    coalesce(sum(opening) FILTER (WHERE month(month) = 1), 0) + sum(entries) AS active_in_year
FROM mart.subject_balance
GROUP BY ALL
HAVING active_in_year > 0
ORDER BY year, study_code;
