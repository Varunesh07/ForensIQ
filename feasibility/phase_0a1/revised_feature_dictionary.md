# Phase 0A.1 | Feature dictionary

[Input map and counts](feature_provenance.csv) gives current and prior raw column names for all proposals. [Field eligibility](field_quality.csv.gz) and [feature eligibility](feature_quality.csv.gz) preserve the evaluation by basis and period. [Feature values](feature_values.csv) includes broad and higher-confidence versions. Exact masks are in [recover.py](scripts/recover.py).

## Notation and units

S means revenue_from_operations, P profit_for_year, A total_assets, E total_equity, C cfo, R trade_receivables intended as current, I inventories, CA total_current_assets and CL total_current_liabilities. All monetary inputs are INR crore. L(x) is the immediately preceding fiscal value on a comparable basis. g(x) = x / L(x) − 1. avg(x) = (x + L(x)) / 2. Δ means current minus prior. Ratios are fractions or multiples, with days and case-table percentages explicitly marked.

A denominator must be positive. For average assets or equity require both balances to be positive. Original missing values remain missing. Retain negative net profit in margins, returns and accruals. Cash conversion needs positive PAT. No zero filling or winsorization. Denominators below 0.1% of closing assets trigger a sensitivity flag. This is an analyst diagnostic only.

## Compact family

| Column | Definition | Role and important limitation |
|---|---|---|
| sales_growth | g(S) | Operating scale. Mergers, changed revenue presentation and tiny prior turnover need review. |
| net_margin | P / S | Bottom-line profitability. PAT may reflect non-operating gains. Use a scope-consistent continuing numerator for discontinued activities only where disclosed. |
| asset_growth | g(A) | Capital expansion. Check acquisitions, lease recognition and restructuring. |
| ocf_assets | C / A | Cash generation relative to closing assets. Working-capital cycles matter. |
| accruals | (P − C) / avg(A) | Cash versus earnings divergence. Shared CFO with ocf_assets makes them dependent. Use an ablation check before scoring. |
| current_ratio | CA / CL | Optional liquidity extension. Require correctly scoped subtotals. Held-for-sale treatment, negative working capital and seasonal inventory materially affect interpretation. |

Use the first five as a fixed retrospective sensitivity panel and all six as a fixed richer panel. A five-of-six counterfactual permits varying columns and is unsuitable as a common matrix. The five fixed measures use six distinct input cells across two years. Adding CA and CL raises that count to eight. Turnover and earnings at low-sales holding or property developers deserve separate treatment. Use the _context files to assess sensitivity.

## Other proposals

| Column | Formula | Decision |
|---|---|---|
| ROA | P / avg(A) | Sensitivity return measure. It overlaps margin and asset turnover. |
| ROE | P / avg(E) | Secondary. Require compatible group or shareholder scope and positive equity. |
| debt_equity | Total interest-bearing debt / E | Unavailable. Borrowing columns cannot establish complete interest-bearing debt. |
| interest_cover | EBIT / interest expense | Unavailable. Pure interest and EBIT are not both reliably isolated. |
| ocf_margin | C / S | Alternative cash scale. Avoid stacking both cash ratios without testing overlap. |
| cash_conversion | C / P | Secondary for positive stable profit only. Very small earnings inflate the multiple. |
| receivables_growth | g(R) | Require current bucket verification across both dates and consistent factoring treatment. |
| inventory_growth | g(I) | Goods and inventory-heavy businesses only. Seasonality and acquisitions can dominate. |
| receivable_days | 365 × R / S | Closing balance and all operating revenue proxy. Credit sales are not separately disclosed consistently. |
| fcf_margin | (C + signed capex) / S | Sensitivity only for nonpositive reported outflows. Scope may include intangibles or advances. |
| tr_gap | g(R) − g(S) | Use instead of raw growth when sales divergence is the relevant question and source scope is confirmed. |
| stock_gap | g(I) − g(S) | Goods-business extension. Small bases are common. |
| debt_change | Δ(debt_equity) | Unsupported for the same reason as leverage. |
| days_change | Δ(365 × R / S) | Needs the same credit proxy in both years. |

The missing debt and interest rows list partial proxy columns in the input CSV as a schema audit only. No proxy values were calculated. Inventory, receivables and FCF features remain exploratory. Even when an input is arithmetically available, its business meaning can differ. Financing, insurance and banking templates remain outside scope.

## Reading the outputs

- In feature_provenance, base is the eligible standalone universe before input filters. arithmetic allows a surrounding raw prior year. retrospective requires an eligible predecessor for lagged features and applies all input and perimeter gates. exposed_rows and exposed_inputs use this latter denominator. explicit_free means retrospective with no identified input repair. higher_free adds the stricter quality tests.
- Feature quality gives a separate input_future boolean per feature. Sample columns ending _later record input exposure even if the feature value is withheld. Current row future does not describe all lagged inputs. Full sample history is not required to reconstruct a lag because eligible input years can precede the output panel.
- [Distributions](feature_distributions.csv) use the entire eligible standalone window for missing percentages. A missing distribution for an unsupported feature means zero feasible values. [Denominator review](denominator_review.csv) covers compound differences using every component denominator. In the distribution file those compound denominator columns are intentionally blank.
- [Redundancy](feature_redundancy.csv) gives Pearson, pairwise Spearman, usable overlap and Jaccard overlap of input field/time pairs. No common-case imputation. Null correlations for unsupported features have no numerical interpretation. Compare broad and complete matrices separately.
- [Margin sensitivity](margin_sensitivity.csv) flags low sales relative to assets or other income exceeding sales in absolute magnitude. It changes the analysis sample only in explicitly labelled scenarios. A small base need not represent an error.
