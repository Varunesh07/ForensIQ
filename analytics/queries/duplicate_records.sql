SELECT symbol, basis, fy_end_year, count(*) AS records,
       count(DISTINCT (fy, period_type)) AS distinct_periods,
       count(DISTINCT (fy, period_type, pages)) AS distinct_source_keys,
       string_agg(DISTINCT fy || ':' || period_type, '; ' ORDER BY fy || ':' || period_type) AS periods
FROM statements GROUP BY symbol, basis, fy_end_year HAVING count(*) > 1
ORDER BY symbol, basis, fy_end_year;
