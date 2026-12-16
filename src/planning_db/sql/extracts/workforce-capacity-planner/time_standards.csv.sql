SELECT
    t.site_code AS site,
    act.study_code AS study,
    act.activity_name AS activity,
    r.role_name AS role,
    t.minutes
FROM time_standard AS t
JOIN activity AS act ON act.activity_id = t.activity_id
JOIN role AS r ON r.role_id = t.role_id
ORDER BY ALL
