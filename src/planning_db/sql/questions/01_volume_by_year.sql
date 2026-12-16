/*
area: Operations
title_en: How much work did each site execute every year?
title_es: ¿Cuánto trabajo ejecutó cada centro por año?
why_en: The first number every review asks for. Only the months already closed this year are compared, so an unfinished year does not look like a fall.
why_es: Es la primera cifra que pide cualquier reunión. Solo se comparan los meses ya cerrados del año, para que un año sin terminar no parezca una caída.
shows: window functions, same-period comparison
chart: stacked x=year y=activities color=site_code
*/
WITH yearly AS (
    SELECT year(e.month) AS year, e.site_code, count(*) AS activities
    FROM mart.executed_activity AS e
    CROSS JOIN settings AS cfg
    WHERE month(e.month) <= month(cfg.cutoff_month)  -- January to the last complete month, every year
    GROUP BY ALL
)
SELECT
    year,
    site_code,
    activities,
    round(100.0 * activities / sum(activities) OVER (PARTITION BY year), 1) AS share_pct,
    round(100.0 * (activities / lag(activities) OVER (PARTITION BY site_code ORDER BY year) - 1), 1) AS growth_pct
FROM yearly
ORDER BY year, site_code;
