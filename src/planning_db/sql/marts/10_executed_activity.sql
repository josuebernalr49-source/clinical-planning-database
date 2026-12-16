-- Executed work, one row per appointment, with the names and the main study already resolved.
CREATE OR REPLACE VIEW mart.executed_activity AS
SELECT
    a.appointment_id,
    a.subject_id,
    l.site_code,
    a.location_id,
    coalesce(st.parent_study, act.study_code) AS study_code,
    a.activity_id,
    act.activity_name,
    act.activity_type,
    act.milestone,
    ty.defines_subject,
    date_trunc('month', a.performed_on)::DATE AS month,
    a.target_on,
    a.performed_on,
    a.crf_entered_on,
    a.status
FROM appointment AS a
JOIN appointment_status AS s ON s.status = a.status AND s.is_executed
JOIN activity AS act ON act.activity_id = a.activity_id
JOIN activity_type AS ty ON ty.activity_type = act.activity_type
JOIN study AS st ON st.study_code = act.study_code
JOIN location AS l ON l.location_id = a.location_id;
COMMENT ON VIEW mart.executed_activity IS 'Executed work, one row per appointment. Sub-studies are counted under their main study';
COMMENT ON COLUMN mart.executed_activity.appointment_id IS 'Appointment';
COMMENT ON COLUMN mart.executed_activity.subject_id IS 'Person';
COMMENT ON COLUMN mart.executed_activity.site_code IS 'Site of the location';
COMMENT ON COLUMN mart.executed_activity.location_id IS 'Location';
COMMENT ON COLUMN mart.executed_activity.study_code IS 'Main study (a sub-study shows its parent)';
COMMENT ON COLUMN mart.executed_activity.activity_id IS 'Activity';
COMMENT ON COLUMN mart.executed_activity.activity_name IS 'Name of the activity';
COMMENT ON COLUMN mart.executed_activity.activity_type IS 'Kind of work';
COMMENT ON COLUMN mart.executed_activity.milestone IS 'Role of the activity in the life of a subject';
COMMENT ON COLUMN mart.executed_activity.defines_subject IS 'Does it prove that the person is in the study?';
COMMENT ON COLUMN mart.executed_activity.month IS 'Month of execution';
COMMENT ON COLUMN mart.executed_activity.target_on IS 'Protocol day';
COMMENT ON COLUMN mart.executed_activity.performed_on IS 'Day of execution';
COMMENT ON COLUMN mart.executed_activity.crf_entered_on IS 'Day the form was typed in';
COMMENT ON COLUMN mart.executed_activity.status IS 'State of the appointment';

CREATE OR REPLACE VIEW mart.business_days AS
SELECT
    c.site_code,
    c.month,
    count(*) FILTER (WHERE c.is_business_day) AS business_days,
    max(s.workday_hours) AS workday_hours
FROM calendar AS c
JOIN site AS s ON s.site_code = c.site_code
GROUP BY c.site_code, c.month;
COMMENT ON VIEW mart.business_days IS 'Working days and hours of each site and month';
COMMENT ON COLUMN mart.business_days.site_code IS 'Site';
COMMENT ON COLUMN mart.business_days.month IS 'First day of the month';
COMMENT ON COLUMN mart.business_days.business_days IS 'Working days of the month';
COMMENT ON COLUMN mart.business_days.workday_hours IS 'Hours in a working day';
