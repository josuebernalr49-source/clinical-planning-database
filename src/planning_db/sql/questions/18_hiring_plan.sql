/*
area: Staffing
title_en: Who do we have to hire in 2027, where and from which month?
title_es: ¿A quién hay que contratar en 2027, dónde y desde qué mes?
why_en: Turns the gap into a decision. Gaps shorter than three months are overtime, and a job that can be done remotely may be covered by a site with idle people.
why_es: Convierte la brecha en una decisión. Una brecha de menos de tres meses son horas extra, y un trabajo a distancia lo puede cubrir un centro con gente libre.
shows: gaps and islands, best match with QUALIFY, salary in force
chart: none
*/
WITH gaps AS (
    SELECT
        c.site_code, c.role_id, c.month, c.fte_gap,
        -- consecutive months share the same island number
        date_diff('month', DATE '2000-01-01', c.month)
            - row_number() OVER (PARTITION BY c.site_code, c.role_id ORDER BY c.month) AS island
    FROM mart.capacity_month AS c
    CROSS JOIN settings AS cfg
    WHERE c.series = 'Conservative' AND year(c.month) = 2027 AND c.fte_gap > 0.1 * cfg.scale
),
islands AS (
    SELECT
        g.site_code, g.role_id,
        min(g.month) AS from_month,
        max(g.month) AS to_month,
        count(*) AS months_short,
        avg(g.fte_gap) AS average_gap,
        max(g.fte_gap) AS peak_gap,
        ceil(avg(g.fte_gap) / (0.5 * cfg.scale)) * 0.5 * cfg.scale AS needed_fte  -- half-time steps
    FROM gaps AS g
    CROSS JOIN settings AS cfg
    GROUP BY g.site_code, g.role_id, g.island, cfg.scale
    HAVING count(*) >= 3
),
helpers AS (  -- the site with most free people in the same job while the gap lasts
    SELECT i.site_code, i.role_id, i.from_month, c.site_code AS helper, -avg(c.fte_gap) AS free_fte
    FROM islands AS i
    JOIN role AS r ON r.role_id = i.role_id AND r.works_remotely
    JOIN mart.capacity_month AS c
        ON c.series = 'Conservative' AND c.role_id = i.role_id AND c.site_code <> i.site_code
       AND c.month BETWEEN i.from_month AND i.to_month
    GROUP BY i.site_code, i.role_id, i.from_month, c.site_code
    QUALIFY row_number() OVER (
        PARTITION BY i.site_code, i.role_id, i.from_month ORDER BY free_fte DESC, helper
    ) = 1
)
SELECT
    i.site_code,
    r.role_name,
    i.from_month,
    i.to_month,
    i.months_short,
    round(i.average_gap, 2) AS average_gap_fte,
    round(i.peak_gap, 2) AS peak_gap_fte,
    i.needed_fte,
    CASE WHEN h.free_fte >= i.needed_fte THEN 'Cover from ' || h.helper ELSE 'Hire' END AS decision,
    CASE WHEN decision = 'Hire' THEN round(i.needed_fte * c.monthly_cost_usd * i.months_short) ELSE 0 END
        AS new_cost_2027_usd
FROM islands AS i
JOIN role AS r ON r.role_id = i.role_id
JOIN role_cost AS c
    ON c.site_code = i.site_code AND c.role_id = i.role_id AND i.from_month BETWEEN c.valid_from AND c.valid_to
LEFT JOIN helpers AS h
    ON h.site_code = i.site_code AND h.role_id = i.role_id AND h.from_month = i.from_month
ORDER BY i.from_month, i.site_code, r.sort_order;
