/*
area: Staffing
title_en: Was it a weak month, or just a short one?
title_es: ¿Fue un mes flojo o solo un mes corto?
why_en: December and Holy Week have fewer working days. Work per business day separates the calendar from the performance.
why_es: Diciembre y Semana Santa tienen menos días hábiles. El trabajo por día hábil separa el calendario del desempeño.
shows: normalization by business days, indexed series
chart: line x=month y=index color=measure
*/
WITH monthly AS (
    SELECT
        m.month,
        sum(m.quantity) AS activities,
        sum((m.quantity / d.business_days)::DECIMAL(9, 2)) AS per_day
    FROM mart.activity_month AS m
    JOIN mart.business_days AS d ON d.site_code = m.site_code AND d.month = m.month
    WHERE m.series = 'Actual' AND m.month >= DATE '2025-01-01'
    GROUP BY ALL
),
long AS (
    UNPIVOT monthly ON activities AS "Total of the month", per_day AS "Per business day" INTO NAME measure VALUE amount
)
SELECT
    month,
    measure,
    round(amount) AS amount,
    round(100.0 * amount / avg(amount) OVER (PARTITION BY measure), 1) AS index
FROM long
ORDER BY measure, month;
