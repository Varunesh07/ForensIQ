SELECT fy_end_year, basis, count(*) AS statement_records, count(DISTINCT symbol) AS companies
FROM statements GROUP BY fy_end_year, basis ORDER BY fy_end_year, basis;
