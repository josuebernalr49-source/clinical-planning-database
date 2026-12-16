/*
title_en: The income statement adds up to the priced activities, with no difference
title_es: El estado de resultados suma lo mismo que las actividades valorizadas, sin diferencia
severity: error
*/
WITH statement AS (SELECT series, sum(revenue_usd) AS revenue FROM mart.pnl_month GROUP BY series),
lines AS (
    SELECT 'Actual' AS series, sum(p.price_usd) AS revenue
    FROM mart.executed_activity AS e
    JOIN activity_price AS p
        ON p.activity_id = e.activity_id AND p.site_code = e.site_code AND e.performed_on BETWEEN p.valid_from AND p.valid_to
    JOIN settings AS cfg ON e.month <= cfg.cutoff_month
)
SELECT s.series, s.revenue AS statement_usd, l.revenue AS lines_usd
FROM statement AS s
JOIN lines AS l USING (series)
WHERE s.revenue <> l.revenue;
