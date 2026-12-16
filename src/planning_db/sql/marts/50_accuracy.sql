-- Every plan ever published against what really happened, up to the last complete month.
CREATE OR REPLACE VIEW mart.plan_vs_actual AS
WITH planned AS (
    SELECT p.version_id, p.scenario, p.month, p.site_code, p.activity_id, p.quantity
    FROM plan_activity AS p
    JOIN settings AS cfg ON p.month <= cfg.cutoff_month
),
windows AS (
    SELECT v.version_id, v.published_on, c.scenario, v.first_month, least(v.last_month, cfg.cutoff_month) AS last_month
    FROM plan_version AS v
    CROSS JOIN scenario AS c
    CROSS JOIN settings AS cfg
    WHERE v.first_month <= cfg.cutoff_month
),
actual AS (
    SELECT w.version_id, w.scenario, m.month, m.site_code, m.activity_id, m.quantity
    FROM windows AS w
    JOIN mart.activity_month AS m ON m.series = 'Actual' AND m.month BETWEEN w.first_month AND w.last_month
)
SELECT
    version_id,
    scenario,
    month,
    datediff('month', date_trunc('month', w.published_on)::DATE, month) AS months_ahead,
    site_code,
    coalesce(st.parent_study, st.study_code) AS study_code,
    activity_id,
    act.activity_type,
    coalesce(p.quantity, 0) AS planned_quantity,
    coalesce(a.quantity, 0) AS actual_quantity
FROM planned AS p
FULL JOIN actual AS a USING (version_id, scenario, month, site_code, activity_id)
JOIN windows AS w USING (version_id, scenario)
JOIN activity AS act USING (activity_id)
JOIN study AS st ON st.study_code = act.study_code;
COMMENT ON VIEW mart.plan_vs_actual IS 'Planned and executed quantities for every version and scenario. Months ahead counts from the publication month';
COMMENT ON COLUMN mart.plan_vs_actual.version_id IS 'Plan';
COMMENT ON COLUMN mart.plan_vs_actual.scenario IS 'Scenario';
COMMENT ON COLUMN mart.plan_vs_actual.month IS 'First day of the month';
COMMENT ON COLUMN mart.plan_vs_actual.months_ahead IS 'Months between the publication and the month';
COMMENT ON COLUMN mart.plan_vs_actual.site_code IS 'Site';
COMMENT ON COLUMN mart.plan_vs_actual.study_code IS 'Main study';
COMMENT ON COLUMN mart.plan_vs_actual.activity_id IS 'Activity';
COMMENT ON COLUMN mart.plan_vs_actual.activity_type IS 'Kind of work';
COMMENT ON COLUMN mart.plan_vs_actual.planned_quantity IS 'Planned units';
COMMENT ON COLUMN mart.plan_vs_actual.actual_quantity IS 'Executed units';
