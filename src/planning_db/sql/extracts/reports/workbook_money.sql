-- Rows of the Data sheet of the budget workbook.
SELECT
    series,
    month,
    year(month) AS year,
    month(month) AS month_number,
    site_code,
    study_code,
    study_status,
    quantity,
    revenue_usd,
    variable_cost_usd,
    labor_usd,
    margin_usd
FROM mart.pnl_month
WHERE month BETWEEN DATE '2025-01-01' AND DATE '2027-12-01'
ORDER BY year(month), series, month, site_code, study_code
