-- Rows of the FTE sheet of the budget workbook.
SELECT
    c.series,
    c.month,
    month(c.month) AS month_number,
    c.site_code,
    r.role_name,
    c.fte_required,
    coalesce(c.fte_available, 0) AS fte_available,
    c.fte_gap
FROM mart.capacity_month AS c
JOIN role AS r ON r.role_id = c.role_id
WHERE c.series <> 'Actual' AND year(c.month) = 2027
ORDER BY c.series, c.month, c.site_code, r.sort_order
