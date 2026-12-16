SELECT
    strftime(e.month, '%Y-%m') AS month,
    e.site_code AS site,
    act.study_code AS study,
    e.activity_name AS activity,
    count(*) AS quantity
FROM mart.executed_activity AS e
JOIN activity AS act ON act.activity_id = e.activity_id
CROSS JOIN settings AS cfg
WHERE e.month <= cfg.cutoff_month
GROUP BY ALL
ORDER BY ALL
