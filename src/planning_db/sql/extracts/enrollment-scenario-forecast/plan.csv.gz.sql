SELECT
    p.scenario,
    p.site_code AS site,
    act.study_code AS study,
    act.activity_name AS visit,
    strftime(p.month, '%Y-%m') AS month,
    p.quantity AS planned_qty
FROM plan_activity AS p
JOIN plan_version AS v ON v.version_id = p.version_id AND v.is_current
JOIN activity AS act ON act.activity_id = p.activity_id
ORDER BY ALL
