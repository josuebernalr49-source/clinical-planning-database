/*
title_en: Prices and salaries are valid in consecutive periods, without gaps or overlaps
title_es: Precios y salarios tienen vigencias seguidas, sin huecos ni traslapes
severity: error
*/
WITH periods AS (
    SELECT 'activity_price' AS source, activity_id || '/' || site_code AS item, valid_from, valid_to FROM activity_price
    UNION ALL
    SELECT 'role_cost', site_code || '/' || role_id, valid_from, valid_to FROM role_cost
)
SELECT source, item, valid_from, previous_end
FROM (SELECT *, lag(valid_to) OVER (PARTITION BY source, item ORDER BY valid_from) AS previous_end FROM periods)
WHERE previous_end IS NOT NULL AND valid_from <> previous_end + 1;
