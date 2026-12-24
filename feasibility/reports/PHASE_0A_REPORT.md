# ForensIQ India | Phase 0A feasibility decision

18 December 2026 · Scope defined by ForensIQ_India.docx and the audit brief

**Proceed with modifications.** Start with retrospective analyst review of standalone statements. An extraction error can produce exactly the profit versus cash-flow divergence the proposal aims to detect. Require source review before interpreting an alert. Defer production scoring, accuracy claims and historical backtesting.

The [candidate file](../samples/candidate_mvp_sample.csv) contains **645 observations from 85 companies**. Of these, 439 still need manual review. Only **54 observations from 35 companies** share the specified ten features and pass automated checks in both input years. These are preliminary passes. The proposed 800 usable observations and ten independently reliable indicators have not been demonstrated. Sources are [audit.py](../scripts/audit.py) and [reconcile.py](../scripts/reconcile.py) in [summary.json](summary.json) and [filters.csv](filters.csv).

## Evidence guide

Every numerical table below identifies its producing output. Unless stated otherwise CSV calculations come from [audit.py](../scripts/audit.py). [verify.py](../scripts/verify.py) compares manual PDF transcriptions. [reconcile.py](../scripts/reconcile.py) adds format, verification and candidate checks. [Data dictionary](data_dictionary.md) defines fields, units, flags and derived columns. [Leakage assessment](leakage_assessment.md) covers historical evaluation.

## 1. Direct inspection and rights

The [site](https://phdsatyam.github.io/Phddata/), [repository](https://github.com/PhdSatyam/Phddata), [download index](https://phdsatyam.github.io/Phddata/downloads.html) and [quality notes](https://phdsatyam.github.io/Phddata/about.html) were accessible. A shallow clone succeeded. Git HEAD was 51a6909436220536e7aedf91bcf1d3624b80776c dated 16 November 2026, 18:15:35 +0530. This is the snapshot date. Per-cell revision dates are unknown. [Manifest](manifest.csv) lists local files, byte counts, pinned source URLs and SHA-256 hashes. Git status was clean. The BRSR agreement CSV has 707 working-tree bytes versus 694 listed. Git reports LF in the index and CRLF locally. All gzip sizes agree with downloads.json ([reconcile.py](../scripts/reconcile.py), summary.size_variance).

| File in downloads | Bytes | Rows | Symbols |
|---|---:|---:|---:|
| fin_tidy.csv.gz | 9,033,480 | 1,220,350 | 1,270 |
| fin_core_wide.csv.gz | 5,380,421 | 28,060 | 1,270 |
| fin_bank_wide.csv.gz | 116,971 | 865 | 37 |
| fin_nbfc_wide.csv.gz | 197,920 | 1,171 | 58 |
| fin_insurer_wide.csv.gz | 18,949 | 123 | 11 |

Sources are [manifest](manifest.csv) and [inventory](dataset_inventory.csv). Sector panels overlap. Never sum these rows. Tidy observations are individual field values, with 129 different field names. Core has 69 financial columns including the raw asset repair trace. Use core for this audit. It preserves statement pages, periods, units and repair notes. The separate files contain specialised items such as advances, deposits, insurance funds and interest income. [Tidy dictionary](tidy_dictionary.csv) gives coverage. Financial JSON exists for 1,270 symbols. BRSR JSON covers 1,234 companies and the index lists 4,176 BRSR years. Also available are Sections A and B, Principles 1–9, unclassified tables and cross-year agreement ([summary](summary.json), [manifest](manifest.csv)).

**Documentation claims.** The site describes automated extraction in crore and roughly 7% flagged. The README reports a 96.7% core page-presence spot check. Page presence alone cannot establish scale, basis or period. The landing page starts history in FY2009–10 while core includes end-year 2009. Tidy has 2,007 flagged basis/end-years and 1,589 flagged symbol/end-years. Broader QC tokens affect 21,774 wide rows. These measures use different definitions ([inventory](dataset_inventory.csv)).

**Attribution for derived files.** Adapted by ForensIQ India from PhdSatyam, [NSE annual report data](https://github.com/PhdSatyam/Phddata/tree/51a6909436220536e7aedf91bcf1d3624b80776c), with filtering, calculated ratios, review classifications and comparisons. The [source licence](https://github.com/PhdSatyam/Phddata/blob/51a6909436220536e7aedf91bcf1d3624b80776c/LICENSE) places extracted data under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Retain credit, source, applicable notices, licence link and changes. Avoid extra restrictions. Site code is MIT with its notice. Issuers retain underlying reports. No redistribution rights were established for the separate NSE snapshot. Keep it internal and review the [NSE data policy](https://www.nseindia.com/static/market-data/nse-data-policy) and applicable terms before external use. The upstream CC licence does not settle third-party rights.

## 2. Grain, identity and continuity

[Inventory](dataset_inventory.csv), [year counts](year_counts.csv), [firm coverage](company_year_coverage.csv), [period collisions](period_collisions.csv) and [name exceptions](repeated_names.csv) support this section.

- There are 15,489 distinct symbol/end-year observations, 15,501 symbol/full-period observations and 28,060 basis-specific rows from FY ending 2009 through 2026. Both bases occur in 12,559 full periods. The 15,412 standalone and 12,648 consolidated rows must remain separate. Equal anchor values across 63 fiscal pairs merit checking and may be genuine.
- Within core, symbol + basis + full fy is unique, with no exact duplicates. Substituting end year creates ten extra records. Statement type alone cannot resolve period collisions or distinguish line items. Tidy is unique on symbol + basis + end year + field but cannot represent those periods distinctly. Retain the file family across panels.
- All symbols join the company index. Repeated names include generic Entity placeholders. Two candidate symbols have placeholder names. Do not join by name. A present-day symbol cannot prove historic issuer continuity.
- Same-basis runs of at least 3, 5, 8 and 10 unambiguous fiscal years occur for 1,215, 1,063, 874 and 803 firms respectively. Runs measure presence. Of 27,584 fiscal, 457 calendar and 19 irregular rows, only unambiguous regular fiscal periods enter features. Fiscal suffix checks found no conflict. Actual month and duration still need reports.
- At least one year with assets, operating revenue, PAT and CFO occurs for 1,248 firms across 23,626 rows. Adding equity, current assets and liabilities, PBT, CFI and CFF leaves 832 firms and 9,940 rows. No row fills all first 66 operating and statement fields, some mutually inapplicable. Neither proxy establishes complete statements.
- Coverage rises from 277 companies in 2009 to 1,263 in 2025 and falls to 1,221 in 2026. Early coverage and the last-year dip warrant caution. The author reports scanned filings and unreadable inputs. Attribution of each gap to listing, delisting, OCR or publication lag is unresolved. Selecting current constituents and long survivors biases results.

![Year coverage](../figures/coverage.png)

## 3. Financial usability

[Field matrix](financial_field_availability.csv) provides exact statement names, counts, years, zeros, negatives and limitations. Percentages use all core basis rows. Non-null company counts are upper bounds. Operating revenue (27,006), PAT (26,174), total assets (25,883) and CFO (26,778) have the strongest practical case for initial investigation. None is universally trustworthy. Trade receivables have 22,745 observations. Confirm split line items and factoring. Missing values remain missing. Reported zeroes remain distinct.

**Feature decision.** [Feature matrix](financial_feature_feasibility.csv) reports all twenty formulas and observed denominators before quality filters. [Candidate availability](candidate_features.csv) gives the filtered counts. Coverage describes arithmetic feasibility.

- Start with sales and asset growth, net margin, ROA, operating cash margin, operating cash/assets and accruals. These seven are populated throughout the candidate. Use receivables growth, approximate receivable days and the growth gap where appropriate. These variables share inputs. Avoid double weighting.
- Add days change and inventory growth or inventory gap selectively. Days uses closing balances and total operating sales in lieu of undisclosed credit sales. Limit inventory metrics to goods businesses. Treat changes in product mix or acquisitions separately.
- Retain losses in margins and accruals. Require positive denominators, both positive opening and closing balances for average assets or equity, and positive PAT for cash conversion. Tiny positive denominators are unstable. Current ratio and ROE cover only 39.36% and 42.33% of core rows respectively.
- Defer debt/equity, its change and interest cover. Current plus noncurrent borrowing can miss leases or maturities. Finance cost is broader than interest. EBIT and pure interest cannot be established consistently. Keep free cash flow margin as sensitivity only, using nonpositive capex as signed outflow. No COGS or isolated depreciation was inferred. Total income can include other income.
- Every growth or change requires the immediately preceding unambiguous fiscal period of the same symbol and basis. The candidate additionally requires a qualifying predecessor before the ten-feature cut. Prior-year source rows may fall outside the final file. No imputation, winsorisation or automatic trimming of jumps.

![Missing fields](../figures/missing.png)
![Candidate distributions with log counts](../figures/distributions.png)

## 4. Quality and validation

[Quality counts](data_quality_summary.csv), [triage](triage.csv), [units](unit_combinations.csv), [core flags](flags_core.csv) and [inventory](dataset_inventory.csv) support these results. Each check reports its own tested base. Untested identities do not count as failures.

| Preliminary class | Basis-periods | Rule in precedence order |
|---|---:|---|
| Unusable for this screen | 4,917 | Ambiguous or nonfiscal period, absent anchor, nonpositive assets or unresolved statement unit |
| Manual verification | 19,182 | Remaining row with any QC token, custom alert, missing/incomplete statement marker or mismatch |
| Pass | 3,961 | Remaining rows with no such warning |

A pass does not establish independent verification. Derived fields may pass. Manual includes administrative repairs as well as genuine risk. Confirmed mismatches override automated status during selection. [Suspicious rows](../samples/suspicious_records.csv) preserve triggers.

Use absolute difference up to ₹0.02 crore plus 0.1% of the larger absolute side as a preliminary rounding and scale allowance. This tolerates small multi-line rounding and grows with statement magnitude. Whole-crore rounding on small statements can still trigger review. Unit factors are compared after multiplying by 1e8 to avoid a meaningless absolute currency tolerance on small multipliers. A corrected unit can legitimately disagree with the printed label.

- Assets versus combined opposite side triggered 456 of 21,137 tests. Independent equity plus both liability buckets triggered 1,160 of 10,406. Current plus noncurrent assets triggered 1,464 of 11,758. Held-for-sale assets or separate buckets can explain differences. Opposite-side reconstruction weakens independence.
- CFO + CFI + CFF versus net change triggered 3,289 of 23,883. FX, overdrafts, acquisitions and other reconciliation adjustments are incomplete. This is a screen only. Operating revenue plus other income versus total income and PBT less tax versus PAT are also partial checks. No independent reported margin series exists for a margin tie-out.
- Check negative stocks, asset/component upper bounds and movements above five times or below one fifth of prior positive values. Such changes can reflect economics, a small base or a changed perimeter. The candidate retains 30 extreme rows ([summary](summary.json)).
- [Format comparison](format_comparison.csv) by reconcile.py finds widespread wide/tidy disagreements at an absolute 1e-6 crore cutoff, which can also capture rounding. Specialised formats may override core. All four anchor values coincide in the final candidate across formats. Both formats originate from the same extraction.

## 5. Issuer evidence

[Verification log](annual_report_verification.csv) and [summary](summary.json), produced by verify.py and reconcile.py, cover 28 distinct company-years across 13 issuers, with both bases for selected Infosys years. The purposive sample includes larger and smaller businesses by reported assets, older and recent statements, 17 manual and 13 preliminary-pass basis rows, and three extreme company-years. Two Gland periods were added after scale review. This is a diagnostic sample with clustered observations.

Own-year annual reports yielded **39 matches, three mismatches and four absent source values**. A separate audited year-end results statement yielded one additional mismatch. Later comparative columns yielded 33 matches and one missing source value. Comparatives do not authenticate original disclosures. Some years were checked only through comparatives. The log records editions, PDF pages, printed units, exact basis and normalized differences. No population error rate follows.

- [Trident FY2018, PDF p. 47](https://assets.tridentindia.com/Annual_report_2017_18_4ba0926750.pdf#page=47) shows ₹6,297.09 crore in assets versus ₹5,970.36 crore in core. The dataset value aligns numerically with the restated April 2017 opening column of the [next report, p. 47](https://assets.tridentindia.com/Notice_AGM_31_08_2019_7efec6a0e7.pdf#page=47). Column confusion is plausible. The extraction path is unproven.
- [Wipro FY2025, p. 173](https://www.wipro.com/content/dam/nexus/en/investor/annual-reports/2024-2025/Integrated-Annual-report-2024-2025.pdf#page=173) shows total equity and liabilities of ₹92,040.10 crore, ₹887.10 crore below core. Both this field and Trident assets carry later-fill notes.
- [Gland FY2025, p. 109](https://glandpharma.com/images/Gland%20Pharma_AR%2024-25_0408%20%28spread%29.pdf#page=109) and [FY2026 audited results, p. 7](https://glandpharma.com/images/Standalone_Financial_Results_for_Q4_FY26.pdf#page=7) report standalone CFO of ₹10,736.73 million and ₹11,352.33 million. Core contains ₹0.001074 and ₹0.001135 crore. The reported unit implies ₹1,073.673 and ₹1,135.233 crore. A million-fold scaling error would manufacture a cash collapse. Quarantine before scoring.

The official NSE endpoint timed out after 12 seconds per original sample issuer ([lookup log](lookup.json), [locate.py](../scripts/locate.py)). Direct Infosys PDF downloads returned HTTP 403. Issuer-hosted PDF text was accessible through web search and the document reader. Page references depend on edition. Transcriptions are reproducible inputs for comparisons. They were read manually and require independent review for formal assurance.

## 6. Industry and candidate selection

The source provides statement families and uneven BRSR activity disclosures. [NSE Nifty 500 CSV](https://archives.nseindia.com/content/indices/ind_nifty500list.csv) downloaded successfully. Its 500 rows include symbol, name, series, industry and ISIN, with unique symbols and ISINs. Exact symbols matched 465 firms. Among exchange Financial Services firms, 62 have at least one nonfinancial template row ([inventory](dataset_inventory.csv)). Template filtering alone is unsafe. The file lacks a historical validity interval. Source financial rows lack ISIN. Names and corporate actions remain to be checked.

**Assumption.** Use a positive analyst-maintained membership list in audit.py, exact NSE matches, nonfinancial exchange classification, core company kind and nonfinancial statement format. This excludes financial institutions by design. Group labels are provisional. The local crosswalk is data/interim/symbol_review.csv. It requires business segment and historical identity checks. There is no dependence on unofficial scraping.

[Industry coverage](industry_coverage.csv) and [peer sizes](peer_sizes.csv) show counts before and after filtering. Final review groups are pharma 16 firms / 124 years, components 16 / 119, FMCG 14 / 114, IT services 14 / 97, chemicals 10 / 74, vehicles 6 / 45, cement 5 / 40 and textiles 4 / 32. Start classification work with the first five. Split formulations from APIs, tyres from other suppliers, household products from foods, engineering from IT outsourcing, and specialty from commodity chemicals. Keep thin groups for own-history review. Even the larger groups cannot support reliable sector tails without further peer validation.

![Industry coverage](../figures/industry.png)

[Filter ledger](filters.csv) records every stage. The eligible pool is 733 rows from 113 companies after requiring ten calculable features, excluding FCF. It is saved locally in data/interim/eligible_pool.csv. Requiring five eligible years per company leaves 645 rows. The FY2017–26 input window yields features from FY2018–26 because a prior period is needed. Only 47 companies have eight consecutive candidate years. The ten-year window and five-year minimum are analytical choices. Counts are bounded by this reviewed mapping. Larger unverified symbol lists would not establish safe expansion.

[Summary](summary.json) distinguishes any ten indicators from a common set. The fixed set is available on 517 rows. Only 206 current rows pass preliminary validation, 66 pass with their predecessor and 54 of those also have the fixed set. Use both_pass and fixed10 as review filters. No feature panel here is certified clean.

## 7. Evaluation and decision gates

[Leakage assessment](leakage_assessment.md) reports 18,376 reconstructed or filled/replaced basis rows affecting 11,308 company-years. Of the final candidates, 528 depend on a current or prior row with some later repair. Treat fiscal-year splits as retrospective stability experiments. Point-in-time backtesting requires archived original filings and timestamps. Current index membership adds survivor bias.

**Recommendation.** There is enough coverage to investigate descriptive distributions, robust within-firm changes and targeted manual review. Repeated company observations, shared feature inputs, very small peer groups and missing outcome labels prevent a defensible claim of ML performance. Extreme values alone cannot distinguish financial anomalies from extraction errors. Verify unit, year, basis, amendments and peer membership before economic interpretation. Next gates are a larger independently checked filing sample, stronger unit and period controls, validated segment histories and a refreshed count of comparable clean pairs. No ML training or product work was performed.

## Reproduction

Run from the workspace root with Python 3.13.7 and Git. Requirements pin the direct runtime dependencies. The original clone and index are in data/raw. The separate issuer transcription constants and lookup log are preserved. Optional locate.py retries the NSE requests into data/interim without altering original evidence.

~~~powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python feasibility/scripts/acquire.py
.\.venv\Scripts\python feasibility/scripts/audit.py
.\.venv\Scripts\python feasibility/scripts/verify.py
.\.venv\Scripts\python feasibility/scripts/reconcile.py
~~~

acquire.py checks the pinned Git state and NSE digest. A changed live index requires the saved local snapshot to reproduce results. The raw sample is a deterministic selection parsed from the core CSV. Source files were left unchanged. The full [machine summary](summary.json) and [file manifest](manifest.csv) accompany this report.
