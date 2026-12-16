SELECT
    e.site_code AS site,
    l.location_name AS location,
    act.study_code AS study,
    e.subject_id AS participant_id,
    s.cohort,
    e.activity_name AS visit,
    e.performed_on AS activity_date,
    e.status,
    s.state AS participant_state,
    e.activity_type
FROM mart.executed_activity AS e
JOIN subject AS s ON s.subject_id = e.subject_id
JOIN activity AS act ON act.activity_id = e.activity_id
JOIN location AS l ON l.location_id = e.location_id
WHERE e.activity_type <> 'Data query'
ORDER BY e.performed_on, e.appointment_id
