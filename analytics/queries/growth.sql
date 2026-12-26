-- Keep unique fiscal records. Ambiguous fiscal keys are excluded before LAG.
WITH annual AS (
    SELECT *, total_assets AS closing_assets FROM statements WHERE period_type = 'fiscal'
    QUALIFY count(*) OVER (PARTITION BY symbol, basis, fy_end_year) = 1
), fields AS (
    SELECT symbol, basis, fy_end_year, closing_assets, field, amount
    FROM annual
    UNPIVOT INCLUDE NULLS (amount FOR field IN
        (revenue_from_operations, total_assets, trade_receivables, inventories))
), history AS (
    SELECT *, lag(fy_end_year) OVER hist AS prior_year,
       lag(amount) OVER hist AS prior_amount
    FROM fields WINDOW hist AS (PARTITION BY symbol, basis, field ORDER BY fy_end_year)
)
SELECT *, CASE WHEN prior_year = fy_end_year - 1 AND prior_amount > 0
                    AND isfinite(prior_amount) AND isfinite(amount) AND amount >= 0
               THEN amount / prior_amount - 1 END AS growth,
       CASE WHEN prior_year = fy_end_year - 1 AND prior_amount > 0 AND closing_assets > 0
               THEN prior_amount < 0.001 * closing_assets END AS small_denominator,
       CASE WHEN prior_year IS NULL OR prior_year <> fy_end_year - 1 THEN 'no consecutive prior'
            WHEN prior_amount IS NULL OR amount IS NULL THEN 'missing'
            WHEN prior_amount = 0 THEN 'zero denominator'
            WHEN prior_amount < 0 OR amount < 0 OR NOT isfinite(prior_amount) OR NOT isfinite(amount)
                 THEN 'invalid amount'
            ELSE 'calculable' END AS status
FROM history;
