SELECT h.site_code AS site, r.role_name AS role, h.fte AS headcount_fte
FROM headcount AS h
JOIN role AS r ON r.role_id = h.role_id
WHERE h.month = DATE '2027-01-01'
ORDER BY ALL
