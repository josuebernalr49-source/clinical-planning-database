/*
area: Subjects
title_en: How many subjects were active each month, and why did the number change?
title_es: ¿Cuántos sujetos hubo activos cada mes y por qué cambió la cifra?
why_en: Every cost per subject hangs on this number. The roll-forward must close: opening + entries - exits = closing.
why_es: De esta cifra dependen todos los costos por sujeto. El balance tiene que cerrar: apertura + ingresos - salidas = cierre.
shows: roll-forward, cumulative sums instead of exploding rows
chart: line x=month y=closing
*/
SELECT
    month,
    sum(opening) AS opening,
    sum(entries) AS entries,
    sum(exits) AS exits,
    sum(closing) AS closing
FROM mart.subject_balance
GROUP BY month
ORDER BY month;
