# Final feature dictionary

All money inputs use INR crore and the standalone perimeter. S is operating sales, P total annual profit after tax, C CFO, A closing total assets, E equity, CA and CL current assets and liabilities. R is current trade receivables, I inventory, K signed nonpositive capital purchases, T profit before tax and F finance costs. A suffix 0 means the immediately preceding comparable fiscal year. avg uses opening and closing balances, both positive. Units are fractions or multiples except the two days fields.

Missing stays null. Require positive denominators and hold component bases below 0.1% of closing assets. Keep negative earnings and cash flows. Receipt of a reported zero requires a label check. Exclude rows under scope review, identified later repairs, tiny bases and known edition conflicts from clean screens. Do not apply the corrected Astra extension until reviewed. All unverified but otherwise eligible rows remain provisional. No interpolation.

Available is the original 0C.1 count. Eligible applies the proposed per-feature gates. For exploratory features it only identifies analyzable records. Matched counts observations with matching input lines in this targeted review before gate exclusions, possibly from comparative columns. Counts are not accuracy estimates. Receivable and inventory growth and their gaps also need a common-edition four-input check. Show financial model roles only as defined in FINAL_MODEL_SPECIFICATION.md.

| Feature | Formula | Role | Available | Eligible | Eligible firms | Matched | Limitation |
|---|---|---|---:|---:|---:|---:|---|
| sales_growth | S/S0 - 1 | core | 1082 | 1063 | 330 | 22 | Shares revenue with both growth gaps. Check recast comparatives |
| net_margin | P/S | core | 1082 | 1040 | 325 | 24 | Total PAT may mix discontinued and continuing operations |
| ROA | P/avg(A) | descriptive | 1082 | 1039 | 325 | 21 | Margin times turnover |
| ROE | P/avg(E) | exploratory | 769 | 712 | 244 | 0 | Both equity dates positive. Attribution and equity scope uncertain |
| current_ratio | CA/CL | descriptive | 683 | 652 | 232 | 14 | Seasonality and held-for-sale scope. No debt inference |
| ocf_margin | C/S | descriptive | 1082 | 1055 | 330 | 24 | Same CFO as cash yield. No double counting |
| cash_conversion | C/P | exploratory | 1027 | 995 | 323 | 24 | Positive PAT only. Explodes near zero |
| receivables_growth | R/R0 - 1 | specialized | 790 | 9 | 9 | 16 | Current trade only. Exclude contract assets and other balances |
| inventory_growth | I/I0 - 1 | specialized | 858 | 12 | 11 | 18 | Inventory-heavy business only. Check valuation policy |
| accruals | (P-C)/avg(A) | core | 1082 | 1031 | 325 | 21 | ROA less CFO/average assets. Timing is not proof of manipulation |
| asset_growth | A/A0 - 1 | core | 1082 | 1064 | 330 | 21 | Acquisitions and fair value changes can dominate |
| receivable_days | 365 R/S | exploratory | 881 | 846 | 283 | 17 | Closing balance and all sales approximation, not credit days |
| fcf_margin | (C+K)/S | exploratory | 830 | 787 | 262 | 0 | OCF margin less capex intensity. Nonpositive signed outflows only |
| tr_gap | R/R0 - S/S0 | specialized | 790 | 9 | 9 | 15 | Compare only aligned maturities and revenue perimeters |
| stock_gap | I/I0 - S/S0 | specialized | 858 | 12 | 11 | 17 | Sector, procurement cycle and restatements matter |
| ocf_assets | C/A | core | 1082 | 1055 | 330 | 24 | Closing capital raises can depress yield |
| days_change | 365 (R/S - R0/S0) | exploratory | 817 | 775 | 269 | 15 | Same sales proxy in each year, no assumed credit sales |
| asset_turnover | S/avg(A) | specialized | 1082 | 1064 | 330 | 21 | Ridge cash predictor only. Margin times turnover equals ROA |
| equity_assets | E/A | descriptive | 806 | 773 | 262 | 0 | Funding share only. Does not measure interest-bearing debt |
| nwc_assets | (CA-CL)/A | descriptive | 683 | 652 | 232 | 14 | Shares both liquidity inputs with current ratio |
| ocf_closing_cl | C/CL | exploratory | 694 | 659 | 235 | 14 | Annual flow versus closing liability stock |
| pbt_margin | T/S | descriptive | 1077 | 1056 | 330 | 0 | Shares the margin denominator. Includes nonoperating items |
| finance_cost_sales | F/S | exploratory | 1056 | 1032 | 324 | 0 | Financing burden only. Not interest coverage |
| capex_sales | -K/S | exploratory | 830 | 792 | 262 | 0 | Cash purchase scope and sign require notes |
| inventory_assets | I/A | descriptive | 899 | 878 | 280 | 18 | Closing stock concentration, varies by operating model |
| receivables_assets | R/A | descriptive | 881 | 846 | 283 | 17 | Maturity bucket and closing assets must be verified |

Astra C3_TR_v1 changes two receivables balances. FY26 now has an arithmetically calculable growth and gap. The panel eligibility table retains a hold pending review. A zero count for matched means no full source confirmation in this selection, not confirmed error. See results/final_feature_classification.csv for input and usage details.

Deferred measures remain debt/equity, debt change, interest coverage, quick ratio, cash ratio, inventory days and credit-sales days. Their evidence requirements are in results/unsupported_features.csv. Do not construct debt service coverage from incomplete cash or debt data.
