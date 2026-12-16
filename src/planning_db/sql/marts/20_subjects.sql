-- From appointments to people: when each subject entered, when they left and which rule decided it.
--
-- Rules, in order:
--   1. Only executed work counts, and only work that defines a subject (no adverse events, no
--      data queries). A sub-study shares its main study's subjects. In mother-infant studies the
--      infant is the subject.
--   2. Entry = the First Activity of the protocol; without one, the first activity.
--   3. Exit = Last Activity or Early Termination. In an extension, the exits of the main phase do
--      not count and the Extension End does.
--   4. Without an exit activity: withdrawn subjects leave at their last record, completed ones
--      (and everyone in a finished study) at their last activity. The rest are still active.
--   5. A site may report exits some months later (site.exit_report_lag_months).
CREATE OR REPLACE VIEW mart.subject_timeline AS
WITH extension AS (
    SELECT
        study_code,
        max(activity_id) FILTER (WHERE activity_name = 'Extension Day 1') AS start_id,
        max(activity_id) FILTER (WHERE activity_name = 'Extension End') AS end_id
    FROM activity
    WHERE activity_name IN ('Extension Day 1', 'Extension End')
    GROUP BY study_code
),
dates AS (
    SELECT
        e.subject_id,
        min(e.performed_on) FILTER (WHERE e.defines_subject AND e.milestone = 'First Activity') AS first_marker,
        min(e.performed_on) FILTER (WHERE e.defines_subject) AS first_activity,
        max(e.performed_on) FILTER (WHERE e.defines_subject) AS last_activity,
        max(e.performed_on) AS last_record,
        max(e.performed_on) FILTER (WHERE e.milestone IN ('Last Activity', 'Early Termination')) AS exit_marker,
        min(e.performed_on) FILTER (WHERE e.activity_id = x.start_id) AS extension_start,
        max(e.performed_on) FILTER (WHERE e.activity_id = x.end_id) AS extension_end
    FROM mart.executed_activity AS e
    LEFT JOIN extension AS x ON x.study_code = e.study_code
    WHERE e.activity_type <> 'Data query'
    GROUP BY e.subject_id
),
decided AS (
    SELECT
        s.*,
        st.status AS study_status,
        site.exit_report_lag_months,
        d.first_marker,
        coalesce(d.first_marker, d.first_activity) AS entry_on,
        d.last_activity,
        d.last_record,
        greatest(
            CASE WHEN d.extension_start IS NULL OR d.exit_marker >= d.extension_start THEN d.exit_marker END,
            d.extension_end
        ) AS exit_marker
    FROM subject AS s
    JOIN subject_state AS state ON state.state = s.state AND state.counts_as_active
    JOIN study AS st ON st.study_code = s.study_code
    JOIN site AS site ON site.site_code = s.site_code
    JOIN dates AS d ON d.subject_id = s.subject_id
    WHERE d.first_activity IS NOT NULL
      AND (st.enrollment_unit = 'Subject' OR s.mother_subject_id IS NOT NULL)
),
exits AS (
    SELECT
        *,
        CASE
            WHEN exit_marker IS NOT NULL THEN exit_marker
            WHEN state = 'Withdrawn' THEN last_record
            WHEN state = 'Completed' OR study_status = 'Finished' THEN last_activity
        END AS raw_exit,
        CASE
            WHEN exit_marker IS NOT NULL THEN 'Exit activity'
            WHEN state = 'Withdrawn' THEN 'Withdrawn: last record'
            WHEN state = 'Completed' THEN 'Completed: last activity'
            WHEN study_status = 'Finished' THEN 'Finished study: last activity'
            ELSE 'Still active'
        END AS exit_rule
    FROM decided
)
SELECT
    subject_id,
    study_code,
    study_status,
    site_code,
    location_id,
    cohort,
    state,
    entry_on,
    CASE WHEN first_marker IS NULL THEN 'First activity (no marker)' ELSE 'First Activity marker' END AS entry_rule,
    date_trunc('month', entry_on)::DATE AS entry_month,
    greatest(raw_exit, CASE WHEN raw_exit IS NOT NULL THEN entry_on END) AS exit_on,
    exit_rule,
    (date_trunc('month', greatest(raw_exit, CASE WHEN raw_exit IS NOT NULL THEN entry_on END))
        + to_months(exit_report_lag_months))::DATE AS exit_month
FROM exits;
COMMENT ON VIEW mart.subject_timeline IS 'One row per subject with entry, exit and the rule that decided each one';
COMMENT ON COLUMN mart.subject_timeline.subject_id IS 'Subject';
COMMENT ON COLUMN mart.subject_timeline.study_code IS 'Study';
COMMENT ON COLUMN mart.subject_timeline.study_status IS 'Status of the study';
COMMENT ON COLUMN mart.subject_timeline.site_code IS 'Site';
COMMENT ON COLUMN mart.subject_timeline.location_id IS 'Location';
COMMENT ON COLUMN mart.subject_timeline.cohort IS 'Cohort';
COMMENT ON COLUMN mart.subject_timeline.state IS 'Current state';
COMMENT ON COLUMN mart.subject_timeline.entry_on IS 'Day the subject entered';
COMMENT ON COLUMN mart.subject_timeline.entry_rule IS 'Rule that decided the entry';
COMMENT ON COLUMN mart.subject_timeline.entry_month IS 'Month of the entry';
COMMENT ON COLUMN mart.subject_timeline.exit_on IS 'Day the subject left; empty while active';
COMMENT ON COLUMN mart.subject_timeline.exit_rule IS 'Rule that decided the exit';
COMMENT ON COLUMN mart.subject_timeline.exit_month IS 'Month the exit is reported, with the delay of the site';

CREATE OR REPLACE VIEW mart.subject_balance AS
WITH flows AS (
    SELECT site_code, study_code, entry_month AS month, 1 AS entries, 0 AS exits FROM mart.subject_timeline
    UNION ALL
    SELECT site_code, study_code, exit_month, 0, 1 FROM mart.subject_timeline WHERE exit_month IS NOT NULL
),
monthly AS (
    SELECT site_code, study_code, month, sum(entries) AS entries, sum(exits) AS exits
    FROM flows
    GROUP BY site_code, study_code, month
),
spine AS (
    SELECT u.site_code, u.study_code, g.month::DATE AS month
    FROM (SELECT site_code, study_code, min(month) AS first_month FROM monthly GROUP BY site_code, study_code) AS u
    CROSS JOIN settings AS cfg
    CROSS JOIN LATERAL unnest(generate_series(u.first_month, cfg.cutoff_month, INTERVAL 1 MONTH)) AS g (month)
)
SELECT
    s.month,
    s.site_code,
    s.study_code,
    (sum(coalesce(m.entries, 0) - coalesce(m.exits, 0)) OVER w
        - coalesce(m.entries, 0) + coalesce(m.exits, 0))::BIGINT AS opening,
    coalesce(m.entries, 0)::BIGINT AS entries,
    coalesce(m.exits, 0)::BIGINT AS exits,
    (sum(coalesce(m.entries, 0) - coalesce(m.exits, 0)) OVER w)::BIGINT AS closing
FROM spine AS s
LEFT JOIN monthly AS m USING (site_code, study_code, month)
WINDOW w AS (PARTITION BY s.site_code, s.study_code ORDER BY s.month);
COMMENT ON VIEW mart.subject_balance IS 'Monthly roll-forward of active subjects: opening + entries - exits = closing';
COMMENT ON COLUMN mart.subject_balance.month IS 'First day of the month';
COMMENT ON COLUMN mart.subject_balance.site_code IS 'Site';
COMMENT ON COLUMN mart.subject_balance.study_code IS 'Study';
COMMENT ON COLUMN mart.subject_balance.opening IS 'Active subjects when the month starts';
COMMENT ON COLUMN mart.subject_balance.entries IS 'Subjects who entered';
COMMENT ON COLUMN mart.subject_balance.exits IS 'Subjects who left';
COMMENT ON COLUMN mart.subject_balance.closing IS 'Active subjects when the month ends';
