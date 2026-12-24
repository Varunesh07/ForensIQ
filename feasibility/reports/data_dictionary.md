# Phase 0A data dictionary

The [matrix](financial_field_availability.csv) doubles as the core column dictionary. [Tidy field counts](tidy_dictionary.csv) include specialised financial formats. Blank means unknown. All percentage columns are on a 0–100 scale. Feature values are fractions, multiples or days.

## Source

- companies.json uses s for NSE symbol, n for extracted name, k for statement family, y for BRSR periods and f for the financial coverage summary. Use the panel to identify gaps. The company JSON under data/f contains a basis tree with key metrics and field arrays. data/c holds BRSR tables. The files do not supply a verified security history.
- symbol, basis and fy identify a wide row within one file. fy_end_year is the integer year of period end. period_type differentiates fiscal, calendar_year and irregular. sector_format describes the extraction template. pages gives source locator hints for BS (balance sheet), PL (income statement) and CF (cash flows). No stable PDF identifier accompanies them. In sector files source may identify an extraction run.
- declared_unit_* and factor_* refer to the printed unit detected and the applied multiplier to INR crore. Specialised files may use unit_* instead. Expected multipliers are rupee 1e-7, thousand 0.0001, lakh 0.01, million 0.1, crore 1 and billion 100. Do not rescale wide amounts again. EPS is per share as printed. Tidy value_crore_or_as_printed requires field context. total_assets_raw_before_repair is provenance, not another asset class.
- Map short and long borrowings to current_borrowings and non_current_borrowings as maturity buckets only. Cash flow lines are signed. CFO is net operations, distinct from cash_generated_from_operations. CFI and CFF denote investing and financing. Equity and liabilities combined is a balance sheet side. Profit for year may include non-controlling interests. Current plus non-current liabilities requires a complete classification. Direct means a column exists. It can still include reconstructed cells.

## Quality vocabulary

[Core](flags_core.csv), [bank](flags_bank.csv), [NBFC](flags_nbfc.csv) and [insurance](flags_insurer.csv) tables enumerate exact tokens and frequencies. Meanings below interpret labels and the author's [method](https://phdsatyam.github.io/Phddata/about.html). Exact thresholds and extraction code were not supplied.

| Token family | Interpretation |
|---|---|
| flagged_scale_outlier, scale_outlier_assets/revenue, field_outlier, implausibly_small, eps_implausible | Tidy plausibility flag or suspect magnitude relative to scale or adjacent years. The suffix or prefix identifies the metric. |
| field_label_has_numbers followed by a field | Numeric text in a label may belong to another column or note. |
| unit_inferred_from_neighbours, unit_corrected, *_unit_corrected, pl_unit_rescaled_to_bs, *_unit_unresolved | Scale inferred from nearby data, changed, aligned to balance sheet, or still unknown. A corrected factor can differ legitimately from the detected label. |
| negative_*, *_exceed* | Unexpected sign or component larger than assets. |
| assets_ne_equity_plus_liabilities, bs_mismatch, pl_mismatch, income_mismatch | Reported sides or statement totals disagree. |
| total_assets_repaired_from_equity_liabilities | Opposite side used to reconstruct assets. Equality then has little evidentiary value. |
| no_balance_sheet, no_pl, no_cf, *_incomplete | Missing statement or incomplete extraction. |
| old_format_bs, bs_balances, bs_MISMATCH, derived_* | Legacy layout, source balance check success or failure, or constructed field. May coexist with qc_flags. |
| calendar_year_report, irregular_period_label | Nonstandard comparison period. |
| values_filled_from_next_report, values_replaced_from_next_report, row_from_next_report_prior_column_only, cross_year_conflict | Later comparative supplied missing values, superseded values, provided the whole observation or disagreed. See [leakage notes](leakage_assessment.md). |
| check_jump, check_mismatch, check_no | Insurer source check suggests discontinuity, mismatch or negative/absent check. Exact check_no semantics undocumented. Treat as unresolved. |

BRSR qc is separate table extraction metadata. Section A can contain product, NIC and turnover rows. Row alignment, split cells, mixed units and multiple activities prevent a direct sector join. BRSR agreement is not a financial accuracy estimate.

## Derived data

- [Features](financial_feature_feasibility.csv) shows exact inputs. g(x) = x / preceding x − 1. delta is current minus preceding. avg is opening and closing mean. TR is closing trade receivables, sales is operating revenue, stock is inventories, CA and CL are current assets and liabilities. prior=1 requires adjacent eligible years. No interpolation. Fixed 365 days is a convention.
- [Triage](triage.csv) uses automated status, source future exposure and extreme movement. issues lists triggered custom checks. Raw flags reside in the source and suspicious sample. Automated status is preserved before PDF review. Read the verification log for overrides.
- [Candidate](../samples/candidate_mvp_sample.csv) is one standalone period per symbol. industry is an analyst hypothesis. n_features counts nonmissing exploratory measures. prior_status and prior_future refer to the exact input predecessor which can be outside the final sample. both_pass requires two automated passes. fixed10 requires sales growth, net margin, ROA, operating cash margin, accruals, asset growth, operating cash/assets, receivables growth, closing receivable days and the receivables growth gap. Shared inputs make some measures redundant.
- Industry years count rows, firms count distinct symbols. eligible precedes the five-year cut. pass is a subset of eligible before that cut. peer_sizes gives final counts by period.
- Verification original is expressed in the printed INR unit. difference_crore equals dataset minus converted original. PDF page numbers are one-based for the linked edition. source_pages are unverified locator hints. field_from_future marks explicit actions or entire reconstructed rows. A later comparative is weaker evidence of the original release.
