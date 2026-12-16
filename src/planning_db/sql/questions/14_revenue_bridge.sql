/*
area: Money
title_en: Why did 2026 revenue miss the budget? Volume, mix or price
title_es: ¿Por qué el ingreso 2026 no llegó al presupuesto? Volumen, mezcla o precio
why_en: "We are below budget" is not an answer. The bridge says how much came from doing less, from doing cheaper work and from prices that grew less than assumed.
why_es: «Estamos por debajo del presupuesto» no es una respuesta. El puente dice cuánto vino de hacer menos, de hacer trabajo más barato y de precios que subieron menos de lo supuesto.
shows: price-volume-mix analysis, range joins on validity dates
chart: waterfall x=step y=amount_usd
*/
WITH lines AS (
    SELECT
        v.planned_quantity,
        v.actual_quantity,
        before.price_usd * (1 + ver.assumed_price_growth) AS budget_price,
        today.price_usd AS actual_price
    FROM mart.plan_vs_actual AS v
    JOIN plan_version AS ver ON ver.version_id = v.version_id
    JOIN activity_price AS before  -- prices in force when the budget was published
        ON before.activity_id = v.activity_id AND before.site_code = v.site_code
       AND ver.published_on BETWEEN before.valid_from AND before.valid_to
    JOIN activity_price AS today  -- prices really applied
        ON today.activity_id = v.activity_id AND today.site_code = v.site_code
       AND v.month BETWEEN today.valid_from AND today.valid_to
    WHERE v.version_id = 'BUD-2026' AND v.scenario = 'Conservative' AND v.activity_type <> 'Data query'
),
totals AS (
    SELECT
        sum(planned_quantity) AS planned_quantity,
        sum(actual_quantity) AS actual_quantity,
        sum(planned_quantity * budget_price) AS budget,
        sum(actual_quantity * budget_price) AS actual_at_budget_price,
        sum(actual_quantity * actual_price) AS actual
    FROM lines
)
SELECT step_number, step, round(amount) AS amount_usd, round(100.0 * amount / budget, 1) AS of_budget_pct
FROM totals
CROSS JOIN LATERAL (
    VALUES
        (1, 'Budget', budget),
        (2, 'Volume', (actual_quantity - planned_quantity) * budget / planned_quantity),
        (3, 'Mix', actual_at_budget_price - actual_quantity * budget / planned_quantity),
        (4, 'Price', actual - actual_at_budget_price),
        (5, 'Actual', actual)
) AS bridge (step_number, step, amount)
ORDER BY step_number;
