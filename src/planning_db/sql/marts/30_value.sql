-- What the work is worth: revenue, variable cost, hours and labor cost of actuals and plan.
-- Unit rates are rounded once, here. Everything after them is exact decimal arithmetic.
CREATE OR REPLACE VIEW mart.unit_labor AS
SELECT
    t.activity_id,
    t.site_code,
    c.valid_from,
    c.valid_to,
    (sum(t.minutes) / 60)::DECIMAL(9, 6) AS hours_per_unit,
    (sum(t.minutes * c.monthly_cost_usd) / (60 * 21 * s.workday_hours))::DECIMAL(9, 4) AS labor_usd_per_unit
FROM time_standard AS t
JOIN role_cost AS c ON c.site_code = t.site_code AND c.role_id = t.role_id
JOIN site AS s ON s.site_code = t.site_code
GROUP BY t.activity_id, t.site_code, c.valid_from, c.valid_to, s.workday_hours;
COMMENT ON VIEW mart.unit_labor IS 'Hours and labor cost of one unit of each activity (a month has 21 working days)';
COMMENT ON COLUMN mart.unit_labor.activity_id IS 'Activity';
COMMENT ON COLUMN mart.unit_labor.site_code IS 'Site';
COMMENT ON COLUMN mart.unit_labor.valid_from IS 'First day of validity of the salaries';
COMMENT ON COLUMN mart.unit_labor.valid_to IS 'Last day of validity';
COMMENT ON COLUMN mart.unit_labor.hours_per_unit IS 'Hours of all the jobs together';
COMMENT ON COLUMN mart.unit_labor.labor_usd_per_unit IS 'Cost of those hours';

CREATE OR REPLACE VIEW mart.activity_month AS
WITH quantities AS (
    SELECT 'Actual' AS series, e.month, e.site_code, e.study_code, e.activity_id, count(*)::DECIMAL(9, 2) AS quantity
    FROM mart.executed_activity AS e
    JOIN settings AS cfg ON e.month <= cfg.cutoff_month  -- an unfinished month is not comparable
    GROUP BY e.month, e.site_code, e.study_code, e.activity_id
    UNION ALL
    SELECT p.scenario, p.month, p.site_code, coalesce(st.parent_study, st.study_code), p.activity_id, p.quantity
    FROM plan_activity AS p
    JOIN plan_version AS v ON v.version_id = p.version_id AND v.is_current
    JOIN activity AS act ON act.activity_id = p.activity_id
    JOIN study AS st ON st.study_code = act.study_code
    WHERE st.status <> 'Cancelled'
)
SELECT
    q.series,
    q.month,
    q.site_code,
    q.study_code,
    q.activity_id,
    q.quantity,
    q.quantity * p.price_usd AS revenue_usd,
    q.quantity * p.variable_cost_usd AS variable_cost_usd,
    q.quantity * l.hours_per_unit AS hours,
    q.quantity * l.labor_usd_per_unit AS labor_usd
FROM quantities AS q
LEFT JOIN activity_price AS p
    ON p.activity_id = q.activity_id AND p.site_code = q.site_code AND q.month BETWEEN p.valid_from AND p.valid_to
LEFT JOIN mart.unit_labor AS l
    ON l.activity_id = q.activity_id AND l.site_code = q.site_code AND q.month BETWEEN l.valid_from AND l.valid_to;
COMMENT ON VIEW mart.activity_month IS 'Actuals (complete months only) and the plan in force with the same columns: quantity, revenue, costs and hours. Cancelled studies are excluded';
COMMENT ON COLUMN mart.activity_month.series IS 'Actual, or the name of a scenario';
COMMENT ON COLUMN mart.activity_month.month IS 'First day of the month';
COMMENT ON COLUMN mart.activity_month.site_code IS 'Site';
COMMENT ON COLUMN mart.activity_month.study_code IS 'Main study';
COMMENT ON COLUMN mart.activity_month.activity_id IS 'Activity';
COMMENT ON COLUMN mart.activity_month.quantity IS 'Executed or planned units';
COMMENT ON COLUMN mart.activity_month.revenue_usd IS 'Quantity x price; empty when nobody set a price';
COMMENT ON COLUMN mart.activity_month.variable_cost_usd IS 'Quantity x supplies and stipends';
COMMENT ON COLUMN mart.activity_month.hours IS 'Quantity x standard time; empty when nobody timed it';
COMMENT ON COLUMN mart.activity_month.labor_usd IS 'Cost of those hours';

CREATE OR REPLACE VIEW mart.pnl_month AS
SELECT
    m.series,
    m.month,
    m.site_code,
    m.study_code,
    st.status AS study_status,
    st.sponsor_id,
    sum(m.quantity) AS quantity,
    coalesce(sum(m.revenue_usd), 0) AS revenue_usd,
    coalesce(sum(m.variable_cost_usd), 0) AS variable_cost_usd,
    coalesce(sum(m.labor_usd), 0) AS labor_usd,
    coalesce(sum(m.revenue_usd), 0) - coalesce(sum(m.variable_cost_usd), 0) - coalesce(sum(m.labor_usd), 0) AS margin_usd
FROM mart.activity_month AS m
JOIN study AS st ON st.study_code = m.study_code
GROUP BY m.series, m.month, m.site_code, m.study_code, st.status, st.sponsor_id;
COMMENT ON VIEW mart.pnl_month IS 'Contribution margin by month, site and study: revenue - variable cost - labor';
COMMENT ON COLUMN mart.pnl_month.series IS 'Actual, or the name of a scenario';
COMMENT ON COLUMN mart.pnl_month.month IS 'First day of the month';
COMMENT ON COLUMN mart.pnl_month.site_code IS 'Site';
COMMENT ON COLUMN mart.pnl_month.study_code IS 'Main study';
COMMENT ON COLUMN mart.pnl_month.study_status IS 'Status of the study';
COMMENT ON COLUMN mart.pnl_month.sponsor_id IS 'Sponsor';
COMMENT ON COLUMN mart.pnl_month.quantity IS 'Executed or planned units';
COMMENT ON COLUMN mart.pnl_month.revenue_usd IS 'Revenue';
COMMENT ON COLUMN mart.pnl_month.variable_cost_usd IS 'Supplies and stipends';
COMMENT ON COLUMN mart.pnl_month.labor_usd IS 'Cost of the hours needed';
COMMENT ON COLUMN mart.pnl_month.margin_usd IS 'Contribution margin';
