-- Investigation queue thresholds are illustrative, not source-validation rules.
SELECT * FROM growth
WHERE abs(growth) >= 5 OR small_denominator OR status = 'zero denominator'
ORDER BY abs(growth) DESC NULLS LAST, symbol, basis, fy_end_year, field;
