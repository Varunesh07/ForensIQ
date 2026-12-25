SELECT basis, count(*) AS statement_records,
       count(DISTINCT symbol) AS companies,
       count(DISTINCT (symbol, fy_end_year)) AS company_years,
       min(fy_end_year) AS first_year, max(fy_end_year) AS last_year
FROM statements GROUP BY GROUPING SETS ((basis), ())
ORDER BY basis NULLS LAST;
