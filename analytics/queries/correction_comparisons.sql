SELECT '0A.1' AS version, symbol, basis, fy_end_year, field,
       dataset AS original_value, reported_crore AS corrected_value, reason, url, page
FROM ledger_a1
UNION ALL
SELECT 'PAT_v1', p.symbol, p.basis, p.fy_end_year, 'profit_for_year',
       o.profit_for_year, p.profit_for_year,
       coalesce(c.explanation, 'Archived PAT mismatch; corrected to total annual PAT'),
       coalesce(e.url, t.url), coalesce(c.page, t.page)
FROM pat_matrix p JOIN original_matrix o USING (id)
LEFT JOIN comparisons_c3 c ON c.id = p.id AND c.field = 'profit_for_year' AND c.count_once
LEFT JOIN evidence_c3 e ON e.key = c.key
LEFT JOIN pat_evidence t ON t.id = p.id AND t.field = 'profit_for_year' AND t.result = 'mismatch'
WHERE p.phase0b_pat_change
UNION ALL
SELECT l.version, l.symbol, l.basis, l.fy, l.field, l.original_crore, l.normalized_crore,
       l.explanation, e.url, l.page
FROM ledger_c3 l LEFT JOIN evidence_c3 e USING (key)
ORDER BY version, symbol, fy_end_year, field;
