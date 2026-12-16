-- People needed against people available, for actuals and for the plan in force.
--   FTE = quantity x minutes / 60 / (business days x workday hours)
CREATE OR REPLACE VIEW mart.capacity_month AS
WITH need AS (
    SELECT m.series, m.month, m.site_code, t.role_id, (sum(m.quantity * t.minutes) / 60)::DECIMAL(16, 6) AS hours
    FROM mart.activity_month AS m
    JOIN time_standard AS t ON t.activity_id = m.activity_id AND t.site_code = m.site_code
    GROUP BY m.series, m.month, m.site_code, t.role_id
),
series AS (
    SELECT 'Actual' AS series, date '1900-01-01' AS first_month, cutoff_month AS last_month FROM settings
    UNION ALL
    SELECT c.scenario, v.first_month, v.last_month FROM scenario AS c CROSS JOIN plan_version AS v WHERE v.is_current
),
available AS (
    SELECT s.series, h.month, h.site_code, h.role_id, h.fte, h.status
    FROM headcount AS h
    JOIN series AS s ON h.month BETWEEN s.first_month AND s.last_month
)
SELECT
    series,
    month,
    site_code,
    role_id,
    coalesce(n.hours, 0) AS hours,
    d.business_days,
    (coalesce(n.hours, 0) / (d.business_days * d.workday_hours))::DECIMAL(16, 8) AS fte_required,
    a.fte AS fte_available,
    a.status AS headcount_status,
    fte_required - coalesce(a.fte, 0) AS fte_gap
FROM need AS n
FULL JOIN available AS a USING (series, month, site_code, role_id)
JOIN mart.business_days AS d USING (site_code, month);
COMMENT ON VIEW mart.capacity_month IS 'Required and available FTE by site, job and month. A positive gap means people are missing';
COMMENT ON COLUMN mart.capacity_month.series IS 'Actual, or the name of a scenario';
COMMENT ON COLUMN mart.capacity_month.month IS 'First day of the month';
COMMENT ON COLUMN mart.capacity_month.site_code IS 'Site';
COMMENT ON COLUMN mart.capacity_month.role_id IS 'Job';
COMMENT ON COLUMN mart.capacity_month.hours IS 'Hours of work';
COMMENT ON COLUMN mart.capacity_month.business_days IS 'Working days of the month';
COMMENT ON COLUMN mart.capacity_month.fte_required IS 'Full-time people needed';
COMMENT ON COLUMN mart.capacity_month.fte_available IS 'Full-time people on the payroll or approved';
COMMENT ON COLUMN mart.capacity_month.headcount_status IS 'Actual or Approved';
COMMENT ON COLUMN mart.capacity_month.fte_gap IS 'Required - available';
