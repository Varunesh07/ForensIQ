WITH population AS (
 SELECT 'F1 all' AS population, symbol, industry, fy_end_year FROM f1
 UNION ALL
 SELECT 'F1 eligible core', symbol, industry, fy_end_year FROM core_population
)
SELECT population, industry, fy_end_year, count(*) AS observations,
       count(DISTINCT symbol) AS companies, count(DISTINCT symbol) < 10 AS thin_group
FROM population GROUP BY population, industry, fy_end_year
ORDER BY population, industry, fy_end_year;
