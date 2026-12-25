WITH values_long AS (
    SELECT '0A.1 eligible amount' AS dataset, basis, field, value
    FROM field_quality WHERE eligible AND NOT missing AND isfinite(value)
    UNION ALL
    SELECT 'C3 ratio', basis, field, value FROM extended_c3
    UNPIVOT (value FOR field IN (sales_growth, net_margin, asset_growth, ocf_assets, accruals,
        ROA, ROE, current_ratio, ocf_margin, cash_conversion, receivables_growth, inventory_growth,
        receivable_days, fcf_margin, tr_gap, stock_gap, days_change, asset_turnover, equity_assets,
        nwc_assets, ocf_closing_cl, pbt_margin, finance_cost_sales, capex_sales, inventory_assets,
        receivables_assets))
    WHERE isfinite(value)
)
SELECT dataset, basis, field, count(*) AS observations, min(value) AS minimum, max(value) AS maximum,
       avg(value) AS mean, median(value) AS median, stddev_samp(value) AS stddev,
       quantile_cont(value, 0.01) AS p01, quantile_cont(value, 0.25) AS q1,
       quantile_cont(value, 0.75) AS q3, quantile_cont(value, 0.99) AS p99
FROM values_long GROUP BY dataset, basis, field ORDER BY dataset, basis, field;
