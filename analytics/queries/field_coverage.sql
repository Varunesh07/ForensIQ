-- Numeric zero is retained; eligibility and verification distinguish unresolved cells.
SELECT basis, field, count(*) AS cells,
       count(*) FILTER (WHERE missing OR value IS NULL) AS missing_count,
       count(*) FILTER (WHERE value = 0 AND NOT missing AND verified) AS verified_zeros,
       count(*) FILTER (WHERE value = 0 AND NOT missing AND NOT verified) AS unverified_zeros,
       count(*) FILTER (WHERE value IS NOT NULL AND NOT eligible) AS unresolved_nonnull,
       count(*) FILTER (WHERE unit = 'quarantine') AS unit_quarantine,
       round(100.0 * count(*) FILTER (WHERE NOT missing AND value IS NOT NULL) / count(*), 2) AS available_pct,
       round(100.0 * count(*) FILTER (WHERE eligible AND NOT missing AND value IS NOT NULL) / count(*), 2) AS eligible_pct
FROM field_quality GROUP BY basis, field ORDER BY basis, field;
