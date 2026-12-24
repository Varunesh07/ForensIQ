# ForensIQ India | Phase 0A.1 financial data recovery

18 December 2026 · Decision for the project described in ForensIQ_India.docx

**Proceed with a bounded retrospective research pilot.** Use the fixed five-feature panel for descriptive statistics, with liquidity as a sixth feature where the statement supports it. Prioritize source review before interpreting a score. Defer live alerts, historical trading claims and broad industry rankings.

The audit recovered **1,082 standalone observations from 335 firms** on the same five higher-confidence features. Of these, **1,044 observations from 329 firms** have no identified later-report input. Requiring current ratio leaves **683 observations from 238 firms**, including **644 from 229 firms** without explicit input repairs. The planning target of 800 is achievable on five variables. It remains unmet on six. These counts measure screening eligibility. Only two six-feature observations had every required cell matched to an original-year statement after applying corrections.

Evidence comes from [fixed-panel comparison](fixed_panel_comparison.csv), [verification overlap](verification_overlap.csv) and [machine summary](summary.json). All changes are confined to the Phase 0A.1 directory. The original archive and Phase 0A outputs were preserved. No statistical or ML model was trained.

## 1. Which sample should be used?

| Dataset | Admission | Rows | Firms | Median occupied industry-year size |
|---|---|---:|---:|---:|
| [A · review](samples/dataset_A.csv) | At least four of six, with net margin and operating cash/assets | 3,394 | 527 | 15 |
| [B · six features](samples/dataset_B.csv) | All six with higher input confidence | 683 | 238 | 3 |
| [C · six, repair-free inputs](samples/dataset_C.csv) | B with no explicit later-report inputs | 644 | 229 | 3 |
| [Fixed five B](samples/fixed_five_B_context.csv) | B rules without the liquidity requirement | 1,082 | 335 | 5 |
| [Fixed five C](samples/fixed_five_C_context.csv) | Same five, no explicit later inputs | 1,044 | 329 | 5 |

Use A for investigation. Use **fixed five B** for pooled analysis and repeat on fixed five C. Use B and C for the supplementary liquidity question. These panels overlap and must not be stacked. B and C are subsets of A for the six-feature definitions. More detailed field settings are in [quality rules](revised_quality_rules.md) and the [feature dictionary](revised_feature_dictionary.md).

![Panel coverage](coverage.png)

[recover.py](scripts/recover.py) calculates main panels, quality and feature counters. [diagnostics.py](scripts/diagnostics.py) produces the [fixed comparison](fixed_panel_comparison.csv), including history sensitivity and the median occupied cell. [dataset_alternatives.csv](dataset_alternatives.csv) gives all tested minimum-count combinations. The five-of-six B alternative reaches 1,122 rows. Its columns vary by observation. The fixed five avoids this ambiguity.

**History.** With the five common variables, a three-observation minimum retains 864 rows across 187 firms. A five-observation minimum retains only 510 across 84. Six-variable B falls from 683 to 274 with a five-observation requirement. These filters count usable observations, even with gaps. Actual consecutive runs of five are available for 50 firms in the fixed five and 25 in six-feature B. Use short histories for cross-sections. Require consecutive years for growth and report the window length for own-history analysis. Evaluate longitudinal baselines only on sufficiently long runs.

**Reporting basis.** The same conditions in consolidated statements produce 845 complete five-variable observations from 272 firms and 550 six-variable observations from 194. They are sensitivity alternatives with different economic coverage. Do not splice them into standalone histories. The source verification in this phase covers standalone only.

Sources for continuity, rank and conditioning are [review.py](scripts/review.py) and [statistical support](statistical_support.csv). See [year coverage](summary.json) for the temporal distribution. Six-variable B has only 12 observations in FY2018 and 130 in FY2026. Recent years dominate.

## 2. Universe expansion and peer feasibility

**Directly inspected.** The [NSE equity file](https://archives.nseindia.com/content/equities/EQUITY_L.csv) has 2,658 listings. It matched 1,267 source symbols but lacks industry. The [Nifty Total Market file](https://archives.nseindia.com/content/indices/ind_niftytotalmarket_list.csv) has 751 rows and supplied 689 industry matches. The [Microcap file](https://archives.nseindia.com/content/indices/ind_niftymicrocap250_list.csv) has 251 rows and matched 224. All its symbols were in Total Market and labels agreed. No equity/index ISIN conflicts were observed. The issuer panel itself has symbols and often unreliable names, without an audited historical ISIN chain.

**Calculated.** The old Nifty 500 match was 465, then an analyst list limited admission to 120. The new positive screening rules identify 579 non-financial candidates, adding 459 beyond that list. Of 1,270 source symbols, 578 have no classification after equity matching, three lack equity matches, 108 are Financial Services, one is Diversified and one uses a specialist template. These are mutually exclusive reasons. Inclusion is a current classification hypothesis. It is not a certification of historic principal activity.

There are 4,522 eligible standalone rows for 572 issuers and 4,193 consolidated rows before feature gating. The original list supplies 1,021 of the standalone opportunities. In six-variable B, 194 records come from outside the old Nifty 500 match. Only 172 B keys overlap the previous 645-row candidate sample. The recovered sample answers a different question from the old ten-feature screen.

**Company metadata.** The financial JSON supplies template family and basis, without dependable industry history. BRSR Section A has 234,501 rows. An NIC token occurs for 1,057 symbols, including 488 without a broader-index classification. This is a potential research source. Mixed activities, shifted cells, changing product weights and unresolved row splits preclude automatic admission based on a header. The audit assigns no fabricated industry.

**Identity limitations.** The start of each financial period and ticker ownership cannot be established from today's index alone. Filter out years ending on or before current listing year. Transfers, mergers, relistings and former exchange listings can lose genuine history. The selected issuers are survivors. No extrapolation to the historical exchange population is warranted.

See [expanded universe](expanded_universe.csv), [period exclusions](universe_filters.csv), [observation-level reasons](exclusion_reasons.csv), [BRSR quality tokens](brsr_qc.csv), [summary](summary.json) and the [archive manifest](evidence_manifest.csv), produced by recover.py and diagnostics.py.

**Peers.** In B, only 18 of 144 occupied industry-year cells have at least ten companies. The median occupied cell contains three firms, giving each firm two other peers. Capital Goods has 134 observations from 45 firms, Healthcare 95 from 35 and Information Technology 58 from 20. Their median occupied cells are 15, 11 and 6 respectively. Automobiles and components together yield 38 observations from 13 firms. Textiles yield nine from four. Capital goods includes unlike businesses. Healthcare combines hospitals and drug producers. Vehicles and suppliers need separation. Treat ten members as a descriptive warning threshold, not a guarantee of power. Small cells cannot support tail estimates. Start with a manually confirmed product-level cohort before any industry ranking.

Sources are [peer cells](peer_group_coverage.csv) and [industry comparison](industry_comparison.csv). Unoccupied cells are omitted.

## 3. Was the original validation too restrictive?

**Yes for blanket exclusion, and insufficient for some extraction errors.** Of the 683 B observations, 370 were previously manual and 349 have a nonempty QC field. Only 111 pass the previous checks in both input years. Conversely IndiGo FY2018 cash-flow mis-scaling and HUL FY2024 current-asset scope differences occurred in previously passing rows. Neither automatic rule set establishes truth.

[Quality dimensions](quality_dimensions.csv) separates completeness, unit signals, accounting, future use, verification and behaviour. [Field quality](field_quality.csv.gz) preserves raw value, adjusted value, suspicion, eligibility and higher-confidence gates. [Feature quality](feature_quality.csv.gz) gives current and lagged effects. [Revised rules](revised_quality_rules.md) specifies the decision table, exceptions and threshold assumptions. The original class is retained for comparison only. The 24 original extreme flags in B remain visible.

### Accounting review

[Quality comparison](quality_comparison.csv) evaluates the full original 28,060 basis-period panel. Revised signals exceed even the integer-print rounding bound. Values between the integer and two-decimal bounds and missing factors have their own uncertain column. Signals can be legitimate accounting differences. Counts below are neither confirmed errors nor the number of rejected observations.

| Screen | Prior alerts | Revised signals | Precision uncertain |
|---|---:|---:|---:|
| Assets vs equity and liabilities side | 456 | 484 | 915 |
| Assets vs current plus noncurrent | 1,464 | 1,690 | 850 |
| Assets vs equity plus two liability buckets | 1,160 | 1,313 | 731 |
| Current assets above total | 55 | 53 | 801 |
| Selected components above current assets | 225 | 222 | 546 |
| Cash flow bridge | 3,289 | 3,252 | 2,213 |
| Income bridge | 4,394 | 4,342 | 1,780 |
| PBT less tax vs PAT | 1,643 | 1,648 | 930 |

The source lacks cell-level printed precision. Removing a universal relative tolerance increases some warnings. Allowing for the statement's scale and distinguishing uncertain rounding reduces others. [Issuer reconciliations](issuer_reconciliations.csv) uses actual printed precision on selected examples.

- Ashok Leyland FY2023 standalone assets include a separate ₹71.92 crore held-for-sale bucket. HUL FY2025 core current assets include ₹23 crore of held-for-sale assets beyond the issuer's labelled subtotal. The broad identity can balance while the current ratio has a different scope. Quarantine the ambiguous HUL subtotal.
- Gland FY2025 cash flows sum to ₹23,123.27 million. The closing balance also needs ₹40.90 million FX movement and opening cash. Even an exactly balancing net cash bridge can carry a common scaling error.
- Tata Chemicals' continuing PAT and discontinued PAT must be separated. Dr Reddy's FY2020 operating revenue plus other income does tie to total income in the inspected edition. The panel does not guarantee these layouts across firms.

## 4. Unit errors and correction policy

**Direct issuer findings.** Gland Pharma's standalone cash flow declares rupees in the dataset with a 1e−7 conversion. The issuer states INR millions, requiring 0.1. Reported CFO was ₹10,736.73 million in FY2025 and ₹11,352.33 million in FY2026. Converted values are **₹1,073.673 and ₹1,135.233 crore**. Core recorded ₹0.001074 and ₹0.001135 crore. The source JSON rounds both to 0.0011. Multiplying rounded extracts would lose information. Read the original printed figures.

The same problem affects investing, financing and PPE purchases at Gland. IndiGo's FY2018–20 standalone cash flows also show million-scale errors, including net movement. For FY2020 IndiGo, CFO, CFI and CFF were ₹69,433.01, −₹45,669.07 and −₹24,074.84 million. Their sum is −₹310.90 million. The raw values also balance after common mis-scaling. FY2018 was checked through a comparative only.

[Source log](source_verification.csv), [issuer details](issuer_reconciliations.csv), [Gland FY2025 pp. 109–110](https://glandpharma.com/images/Gland%20Pharma_AR%2024-25_0408%20%28spread%29.pdf#page=109), [Gland FY2026 p. 7](https://glandpharma.com/images/Standalone_Financial_Results_for_Q4_FY26.pdf#page=7) and [IndiGo FY2020 pp. 106–107](https://www.goindigo.in/content/dam/goindigo/investor-relations/annual-report/2019-20/Annual-Report-InterGlobe-Aviation-Limited-FY-2019-2020.pdf#page=106) support these findings.

**Scale investigation.** [Scale patterns](scale_patterns.csv) and [counts](unit_scale_counts.csv) cover factors 10, 100, 1,000, 100,000 and 1,000,000, by statement. Applied-versus-printed mismatches and joint field movement are different signals. At least one statement was flagged for quarantine in 1,480 rows across 391 issuers before verified overrides. This does not establish 1,480 errors. The [review queue](unit_quarantine.csv) includes the original pages and conversion metadata. Neither economic plausibility nor a power-of-ten fit authorizes rescaling.

**Audit trail.** [Part 1](correction_ledger.csv) and [append-only part 2](correction_ledger_part2.csv) preserve 33 corrections for eight issuers. The [combined view](corrections_all.csv) contains 23 unit fixes, seven current-receivable bucket fixes, two wrong-period balance-sheet values and one profit classification fix. Twenty-six are own-year evidence and seven are comparative-only. Corrections are scoped to individual cells. The base data is unchanged. See [ledger digest](ledger.sha256) and [addendum digest](ledger_part2.sha256). The write-once checks in evidence.py and extra.py stop conflicting regeneration.

## 5. The seven apparent anomalies

[Case table](anomaly_case_investigations.csv) compares unrounded inputs. Growth uses current trade receivables in both periods. Current and noncurrent amounts are not interchangeable. [Source verification](source_verification.csv) records each year, printed unit, page, URL, local hash, vintage and comparison. All cases are standalone.

| Issuer and end year | Original indication | Recalculation and classification |
|---|---:|---|
| [Bharat Forge 2019](https://www.bharatforge.com/AR2019/pdf/Standalone_Financial_Statements.pdf#page=50) | 9,560.6% | **26.11%**. Confirmed extraction error. Noncurrent ₹233.77 million was the prior denominator. Current balances were ₹17,908.03m and ₹22,583.59m. |
| [Caplin Point 2018](https://www.caplinpoint.net/wp-content/uploads/2021/10/AnnualReport-3.pdf#page=96) | 2,593.6% | **2,593.82%** using the FY2018 comparative. Financially valid but unusual. The original FY2017 ₹320.59 lakh became ₹320.56 lakh in the comparative, against ₹8,635.31 lakh current. Ind AS transition on p. 101 warrants separate treatment. The cause of the growth remains unresolved. |
| [Ashok Leyland 2023](https://www.ashokleyland.com/backend/wp-content/uploads/2024/03/Financial-Results-for-the-year-ended-March-31-2023.pdf#page=3) | 2,000% | **31.19%**. Confirmed scope error. ₹0.03 and ₹0.63 crore were noncurrent. Current balances were ₹3,096.35 and ₹4,062.08 crore. Prior value is comparative. |
| [Dr Reddy's 2020](https://www.drreddys.com/cms/cms/sites/default/files/2021-08/annualreport2020.pdf#page=114) | 1,437.2% | **24.77%**. Confirmed scope error. ₹113m and ₹1,737m were noncurrent. Current balances were ₹37,177m and ₹46,387m. The FY2019 note identifies out-licensing in the noncurrent bucket. |
| [Coforge 2026](https://investors.coforge.com/hubfs/Outcome-of-Board-Meeting-Q4-FY26.pdf?hsLang=en#page=16) | 887.3% | **70.17%**. Confirmed scope error. Restated current ₹14,470m vs ₹24,623m. Page 18 note 5 describes Cigniti amalgamation and retrospective presentation. Retain the residual increase for investigation. The comparative cannot stand in for original FY2025. |
| [Biocon 2023](https://www.biocon.com/docs/Biocon_Integrated_Annual_Report_2023.pdf#page=183) | 142.9% margin | **142.93%**. A legitimate event explains the result. PAT ₹28,484m on ₹19,929m operating revenue includes a ₹28,628m Syngene stake-sale gain. Flag the event and preserve it. |
| [Tata Chemicals 2020](https://www.tatachemicals.com/tata/sites/default/files/2025-09/integrated-annual-report-fy-2019-20_68d3e1ed58b2f.pdf#page=63) | 211.2% margin | **23.01% continuing margin**. Confirmed label error related to the consumer business demerger. ₹6,168.40 crore was discontinued profit. Total PAT ₹6,840.22 crore / continuing sales gives 234.23%, still mismatched. Use ₹671.82 crore continuing PAT / ₹2,920.29 crore continuing sales for the case only. |

The four receivable cases show a recurring extraction problem. They establish no issuer misconduct. Caplin's balance-sheet asset and inventory fields separately used a prior-year column. Its verified receivables growth remains economically unusual. Do not turn any of these findings into a fraud label.

## 6. Field provenance and leakage

The original 18,376 exposed rows include overlapping actions. Parsing [field actions](field_actions.csv) yields 72,039 fills, 13,971 replacements, 2,467 reconstructed-row markers, 65,310 comparative differences and 16,715 unresolved conflicts. A whole-row reconstruction exposes all values. Each feature unions only its required current and prior cells. A later comparative may be correct and still unavailable at the historical decision date.

For example, 3,319 of 3,777 broad sales-growth calculations touch a repaired row, while only 222 use explicitly repaired sales inputs. For accruals the corresponding counts are 2,947 vs 318 out of 3,375. See [feature provenance](feature_provenance.csv). In six-feature B, 550 rows have an exposed current or preceding record, while 39 use an affected selected field. C keeps the remaining 644. Only 133 of those pairs avoid all row-level exposure.

![Feature exposure](exposure.png)

**Defensible claims.** Retrospective review is possible. A chronological holdout can test robustness across fiscal eras if preprocessing and reference distributions use earlier observations only, with firm-aware dependence and a separate C sensitivity. It cannot establish as-of performance. Neither C panel eliminates indirect derivations, future-assisted unit decisions, retrospective scope review, current membership bias or unrecorded restatements. True backtesting requires immutable original filings, exchange announcement times, revised vintages and time-dependent issuer and sector membership.

## 7. Independent verification and remaining uncertainty

There were **209 manual cell comparisons** across 16 issuers, 33 company-years and eight matched broad industries. These include targeted rechecks, multiple line items, parallel vintages and cells used for correction. They are not independent trials.

| Evidence vintage | Match to original extraction | Difference | Missing extraction |
|---|---:|---:|---:|
| Own-year statements, including audited annual results | 87 | 27 | 5 |
| Later comparative | 69 | 17 | 4 |

[Verification groups](verification_groups.csv), [strata](strata.csv) and [edition checks](edition_checks.csv) break down the sample by company, field, year source, original validation status and sector. Prior manual and pass observations are represented. Excluded rows were investigated separately through unit and identity screens. The PDF sample does not estimate the error rate in the old unusable class.

- The separate expansion check covered KRBL, Newgen, Godrej Agrovet, Rallis and VIP Industries. Its 36 own-year cell comparisons matched. These checks were deliberately prevented from upgrading their sample eligibility. The [KRBL FY2024 original](https://krblrice.com/wp-content/uploads/2024/08/KRBL-Annual-Report-2024.pdf#page=88) shows CFO ₹22,592 lakh. The [FY2025 comparative](https://krblrice.com/wp-content/uploads/2025/08/KRBL-Annual-Report-2025.pdf#page=160) shows ₹22,325 lakh. Keep the original and investigate presentation changes separately.
- Comparing corrected core inputs in B to the inspected statements yielded 54 matching own-year and 30 matching comparative cells. Corrections themselves used some of these sources. Only **two** B observations have all inputs independently locatable in own-year editions. Nine have full coverage when comparative matches are admitted. This leaves substantial unverified exposure. See [effective checks](effective_checks.csv) and [overlap](verification_overlap.csv).
- The [manifest](evidence_manifest.csv) covers 15 saved PDFs and seven local web-transcription extracts. Where direct retrieval returned HTTP errors or encountered certificate problems, the issuer document's web reader supplied the transcribed values. An extract hash authenticates the local record only. It does not authenticate the inaccessible PDF. See [initial retrieval](evidence/download_log.json) and [additional retrieval](evidence/additional_log.json). The TCS annual PDF returned 403. Verification used the issuer's standalone results edition instead. Page references vary by edition. [Coforge note](evidence/co18.png) was also inspected visually.

## 8. Feature selection and model feasibility

[All twenty definitions](revised_feature_dictionary.md), [distributions](feature_distributions.csv), [denominators](denominator_review.csv) and [all pair comparisons](feature_redundancy.csv) use separate eligibility masks. Correlations below use pairwise complete retrospective standalone values across the eligible universe, before requiring a complete six-feature panel.

| Pair | Shared observations | Pearson | Spearman |
|---|---:|---:|---:|
| Receivables growth and growth gap | 2,961 | 0.997 | 0.761 |
| Operating cash margin and operating cash/assets | 4,066 | 0.070 | 0.706 |
| Accruals and operating cash/assets | 3,375 | −0.474 | −0.567 |
| Accruals and operating cash margin | 3,360 | −0.042 | −0.532 |
| Net margin and ROA | 3,507 | 0.037 | 0.690 |

Strong rank dependence with weak linear correlation warrants inspecting denominator and tail sensitivity. Avoid duplicate sales-divergence features. Choose one cash scale. The accruals measure retains a specific cash-versus-profit interpretation but is mechanically linked to CFO. Compare results with and without it. Defer total debt, its change and interest cover because the required components cannot be established. Restrict inventory measures to businesses where stock is meaningful. Keep receivables metrics under source verification and FCF under signed-capex review.

**Recommended research variables.** Sales growth, net margin, asset growth, operating cash/assets and accruals form the common panel. Add current ratio for the six-variable analysis. Liquidity is the principal coverage cost. Current liabilities are absent in 1,825 of 4,522 eligible standalone rows ([field summary](field_summary.csv)). Do not impute missing balances or combine unlike credit and working-capital cycles.

**Denominator sensitivity.** The five-feature B margin ranges from −317.08 to 91.87 as fractions. These extremes reflect cases such as DBREALTY with very small operating sales relative to other income. Flagging thin sales or other-income dominance isolates 14 observations. In the 1,068 remaining observations the median stays near 9.60%. This is a sensitivity exercise. All observations are preserved and no claim of error follows from magnitude alone. See [scope.py](scripts/scope.py) and [margin sensitivity](margin_sensitivity.csv).

**Statistics and regression.** Both complete panels have full standardized column rank with condition numbers around 1.69 and 2.10 respectively. They support exploratory pooled summaries and low-dimensional regression with a separately defined outcome, firm-clustered uncertainty and time controls. These diagnostics alone do not establish power, stable industry estimates or financial correctness. Avoid regressing one algebraic transformation on its components. Six-feature B contains 66 firms with only one observation and another 61 with two. A robust within-company baseline is possible only in a smaller subset. See [statistical support](statistical_support.csv) and [summary](summary.json).

**Isolation Forest.** A future controlled exploratory experiment is reasonable on the pooled panels after validating high-leverage inputs. Require transparent robust-statistical baselines, temporal stability checks, reruns without repaired inputs, near-zero denominator review and original-filing checks for top-ranked cases. Industry-specific forests and production anomaly scores are unsupported by the current peer counts. No experiment was run in this phase.

## 9. Decision gates and reproduction

1. Hold a separate blind source sample across old and newly admitted issuers. Confirm both years, statement scope, units and publication vintage. Assess the effect of sparse early-year coverage before evaluating historical performance.
2. Audit current/noncurrent labels, held-for-sale subtotals and current versus prior columns systematically. Validate related financial inputs when any statement has a scale issue. Preserve corrections by edition.
3. Establish segment-level comparability, historical security mappings and delisted issuers before sector claims. Obtain appropriate data permissions before redistribution.
4. Treat confirmed errors, financial events and unexplained extremes as different outcomes. The next decision is a limited research evaluation after these checks.

**Reproduce offline** from D:/ForensIQ using the existing Python 3.13 environment. The [entry point](scripts/run.py) calls the recovery, diagnostics, reconciliation, sensitivity and figure scripts. It reads the original source panel and Phase 0A outputs without running the old generating scripts.

~~~powershell
.\.venv\Scripts\python -X utf8 feasibility/phase_0a1/scripts/run.py
~~~

[Dependencies](requirements.txt) are pinned. [evidence.py](scripts/evidence.py) and [extra.py](scripts/extra.py) contain manual printed-value transcriptions. The comparisons are reproducible, while manually interpreting statement labels remains a human step. [fetch.py](scripts/fetch.py) and [additional.py](scripts/additional.py) document retrieval. Live sources can change. Use the local evidence files for the frozen comparison. [render_evidence.py](scripts/render_evidence.py) reproduces the inspected Coforge page. Diagnostics verify sizes against all 2,537 original manifest entries, hashes of original CSV, gzip and index inputs, archived evidence references, ledger hashes, sample nesting, key uniqueness and explicit selected-input exclusion. [Summary](summary.json) stores core results and the original Git commit.

**Attribution and use.** Derived from PhdSatyam's [Phddata snapshot](https://github.com/PhdSatyam/Phddata/tree/51a6909436220536e7aedf91bcf1d3624b80776c), under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). ForensIQ filtered, compared, corrected and derived features. Retain attribution, licence and change notices. Exchange metadata and issuer reports have separate rights. Public access did not establish a redistribution licence for these files. Review [NSE terms](https://betanseapi.nseindia.com/static/nse-terms-of-use) and [data sharing policy](https://nsearchives.nseindia.com/s3fs-public/inline-files/NSE_Data_Sharing_and_Usage_Policy_0.pdf) for the intended use. Keep exchange-derived crosswalks and archived reports local pending clearance.

