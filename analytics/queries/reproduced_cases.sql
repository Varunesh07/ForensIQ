-- General SQL candidates joined to archived evidence; source rates use the archived edition.
SELECT g.symbol, g.basis, g.fy_end_year, g.field, g.prior_amount, g.amount,
       100 * g.growth AS original_growth_pct, g.small_denominator,
       c.source_den, c.source_num, 100 * (c.source_num / nullif(c.source_den, 0) - 1) AS source_growth_pct,
       c.classification, c.explanation, c.url, c.page, c.prior_evidence,
       prior.reported_crore AS ledger_prior_override,
       current.reported_crore AS ledger_current_override,
       CASE WHEN prior.reported_crore IS NOT NULL OR current.reported_crore IS NOT NULL
            THEN 100 * (coalesce(current.reported_crore, g.amount) /
                        nullif(coalesce(prior.reported_crore, g.prior_amount), 0) - 1)
       END AS ledger_growth_pct
FROM growth_outliers g JOIN cases_a1 c
    ON g.symbol = c.symbol AND g.basis = c.basis AND g.fy_end_year = c."end"
LEFT JOIN ledger_a1 prior ON prior.symbol = g.symbol AND prior.basis = g.basis
    AND prior.field = g.field AND prior.fy_end_year = g.prior_year
LEFT JOIN ledger_a1 current ON current.symbol = g.symbol AND current.basis = g.basis
    AND current.field = g.field AND current.fy_end_year = g.fy_end_year
WHERE g.field = 'trade_receivables' AND c.metric = 'current TR growth'
  AND abs(g.amount - c.raw_num) < 0.0001 AND abs(g.prior_amount - c.raw_den) < 0.0001
ORDER BY abs(g.growth) DESC;
