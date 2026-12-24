# Historical evaluation and data lineage

All counts here come from [audit.py](../scripts/audit.py) in [inventory](dataset_inventory.csv), [core flags](flags_core.csv) and [field actions](repair_fields.csv), plus [reconcile.py](../scripts/reconcile.py) in [summary](summary.json).

**Finding.** The source uses later comparative columns. The affected union is 18,376 of 28,060 core basis-periods and 11,308 of 15,489 distinct symbol/end-year pairs. Removing affected rows leaves 9,684 basis-periods. Requiring every available basis to be free of explicit repairs leaves 4,181 symbol/end-year pairs. These figures precede other quality filters.

Read xyear_notes as semicolon-separated action and argument pairs. filled_from_next_prior supplies a missing field. replaced_from_next_prior overwrites an earlier extraction. source_report identifies a reconstructed row, so consider every populated cell exposed. The corresponding QC counts of 14,687, 5,243 and 2,467 overlap. Fills include PAT in 1,177 rows, CFO in 750, revenue in 462 and assets in 134. See repair_fields.csv for all actions and repair_bank.csv, repair_nbfc.csv and repair_insurer.csv for other formats. Sector files overlap the core universe.

differs_from_next_report_prior records disagreement. conflict_unresolved signals an unresolved discrepancy. Neither proves replacement or distinguishes a financial restatement from changed presentation, scale, misalignment or extraction error. total_assets_raw_before_repair covers a narrow case. No complete original-value ledger, announcement timestamp or vintage history exists in the wide or tidy panel. Flags and inferred units based on neighbours may themselves use future information.

**Effect on the proposed sample.** Explicit later information affects 345 candidate rows directly and 528 when the predecessor is included. Only 117 pairs have no explicit repair in either period. The boolean future is row-level and conservative. Even unrelated fills count. For a narrower sensitivity analysis mask the union of repaired feature inputs at both dates, including all fields on source_report rows. Recompute every lag after masking. Keep repaired and original-only results separate.

**Evaluation decisions**

- Retrospective review is feasible with clear provenance and PDF confirmation of flagged cases.
- Chronological evaluation can test stability of retrospective rankings. Freeze training transformations, use only preceding firm history and available peer data, and exclude feature windows containing later repairs. Respect an information cutoff even when calculating training flags. Report sensitivity to conflicts, scale inference and the current survivor universe. A fiscal split cannot restore historical vintages.
- Point-in-time backtesting is unsupported. It needs immutable original disclosures, exchange publication times, filing amendments with effective timestamps, historic security and sector mappings, delisted firms and as-of reconstruction. Release each observation only after publication. Never silently backfill an earlier vintage.
