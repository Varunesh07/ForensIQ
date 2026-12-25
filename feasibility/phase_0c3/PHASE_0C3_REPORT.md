# ForensIQ India • Financial validation and prototype decision

## A. Executive summary

**Decision 3 — proceed with the original five-feature prototype and validated specialized extensions.** Keep a research release of 1,082 standalone observations for 335 issuers. The proposed provisional core filter leaves 1,029 observations for 325 issuers. Those 1,029 have passed the specified row rules, not comprehensive source validation.

The material change from 0C.2 is stricter working-capital eligibility. Two wrong receivables balances survived the prior higher-quality field checks. The model can amplify a classification error without any change in underlying business behavior. Separate source reconciliation from financial review. Preserve the historical ranking and show the reason for every hold.

## B. Independent source verification

The sample comprises the 18 prescribed observations and nine supplementary observations at eight additional companies. CERA FY22, Dabur FY24, Tech Mahindra FY25, Subros FY23, Avenue Supermarts FY25, GRSE FY24, Emami FY24 and Astra Microwave FY25 cover consumer, manufacturing, technology and project businesses, ordinary movements, large and small balances and adverse cash flow. Astra FY26 was added to trace the prior-year repair. Access to evidence influenced selection. No random-sample or independent-reviewer claim is made.

| Evidence actually used | Annual reports | Audited results |
|---|---:|---:|
| New local PDFs | 4 | 3 |
| Reused Phase 0B PDFs | 17 | 2 |
| Full filings inspected online only | 2 | 4 |
| Total | 23 | 9 |

All 26 local evidence PDFs have binary hashes. Six web-only sources carry direct URLs, pages and a transcript hash. No binary hash was fabricated. Download failures are retained in [the log](results/source_acquisition_log.csv). The source for Tips FY24 is the FY25 comparative, despite the saved filename. Netweb's AGM notice was excluded in favor of audited results. PDS FY25, TBO Tek FY26 and Manorama FY25 remain without usable lines.

Twenty-four of 27 selected observations yielded source lines. Prior columns extend the actual checks to **23 issuers, 46 distinct fiscal company-years and 253 distinct cells**. Of these 194 are represented by original-year lines and 59 by comparatives alone. Across editions there were 287 checks. Deduplication uses symbol, standalone basis, fiscal end year and field. The original-year statement takes precedence in the unique count. This does not erase later restatements.

| Unique outcome against F1 / 0C.1 | Cells |
|---|---:|
| Within half the last printed unit plus floating tolerance | 237 |
| Source line available, extraction absent | 12 |
| Newly confirmed extraction errors | 2 |
| Unresolved prior asset comparative | 1 |
| Revenue perimeter conflict | 1 |

Thus 241 distinct numerical comparisons were possible. The 12 absent values include nine trade balances, two inventory balances and one current asset subtotal. These were not silently imputed. Of 44 distinct current trade cells 33 matched, nine were missing and two wrong. Of 37 inventory cells 35 matched and two were missing. Counts include targeted follow-up and repeated issuer histories. Do not extrapolate an accuracy rate.

Printed standalone annual columns were read separately from quarterly or consolidated figures. Convert lakh by dividing by 100, million by 10 and rupees by 10 million. Preserve negative cash, blanks and original presentation. See [all editions](results/financial_cell_comparisons.csv), [source index](results/evidence_manifest.csv) and [page notes](evidence/notes.md).

### Corrections and comparative sensitivity

- **Astra Microwave**. The [FY25 report p172](https://astramwp.com/wp-content/uploads/2025/08/Astra-Annual-Report-FY25.pdf#page=172) shows current trade receivables of 78,275.82 lakh. The [FY26 filing p8](https://nsearchives.nseindia.com/corporate/ASTRAMICRO_26052026120501_OutcomeofBM.pdf#page=8) shows current 68,692.41 lakh versus 78,275.82 lakh and a distinct non-current 651.06 lakh versus a dash. The inherited FY25 zero had later-source exposure. FY26 used the non-current balance. Correct current amounts are 782.7582 and 686.9241 crore, replacing 0 and 6.5106. This is one bucket problem affecting two cells. The FY25 receivable-days proxy moves from 0 to 273.60, FY26 from 2.06 to 216.95. The change becomes −56.65 days. FY26 growth is −12.24% and the sales gap −22.91 points. FY25 growth stays missing because the original preceding input was not independently recovered into the eligible series.
- Both years were outside F5. No training record changes. Fixed FY2018–22 moments reproduce all original F5 chronological Z-maximum scores. Adding FY26 provisionally yields 0.06836, rank 297 of 338, with no old F5 rank. The five core ratios and all historical scores remain untouched. The new candidate version and seven feature changes are in [C3_TR_v1](datasets/extended_C3_TR_v1.csv) and [sensitivity](results/correction_sensitivity.csv).
- Netweb FY26 note 4, p9, changes FIFO to moving weighted average. FY25 inventory falls from 2,228.33 to 2,212.95 million in the later comparative. The inventory gap moves from 171.15 to 173.66 percentage points. Tech Mahindra FY25 p481 note 35 documents merger restatement. Suven FY24 turnover and inventory differ by 0.01 lakh between editions. Valor FY23 assets differ by 45.4734 crore. Preserve editions and investigate the unexplained difference. None of these was entered as an automatic correction.
- [ITC results pp4–5](https://nsearchives.nseindia.com/corporate/ITC_22052025181810_SE_Results_.pdf#page=4) confirm the earlier correction. Original profit 15,103.76 crore was the discontinued subtotal. Continuing profit 20,091.85 brings total profit to 35,195.61. The archived Z maximum moved from rank 423 to 14. Continuing revenue and total PAT are not scope aligned. The FY24 comparative revenue of 67,292.60 differs from the 70,105.29 original panel value. Keep the corrected amount but hold this comparison. It is not a new Astra-like error.

## C. Real-company investigations

All 18 received a structured review. Fifteen have numerical filing evidence, one of those only a later comparative. Results are single-review interpretations pending independent adjudication. Initial source reading preceded detailed ranking review where possible. The selection labels and some prior findings were already known. No blinding guarantee.

| Code | Outcome | Count |
|---|---|---:|
| 1 | Confirmed extraction or reporting inconsistency | 1 |
| 2 | Valid unusual financial behaviour | 6 |
| 3 | Explained exceptional business event | 2 |
| 4 | Potential concern requiring follow-up | 4 |
| 5 | Inconclusive | 5 |

![Review categories](figures/outcomes.png)

The [case register](results/real_case_investigations.csv) contains raw inputs, basis, ratios, source pages, prior values, supported peer or pooled medians, ranks, cash residuals and two questions per case. Selection strata describe how a record was found, not the sole applicable method.

- Agreement surfaced E2E's preferential capital and asset expansion, and Websol's revenue rebound from a very low base. [E2E FY25 pp106–110](https://e2e-mainsite-ui.objectstore.e2enetworks.net/Financial_Compliance/Financial_Information/Annual_Reports/FY_2024_2025_2024_2025.pdf#page=106) supports a funding explanation. Websol's filing supports the amounts without establishing the full operational cause.
- Statistical cases were Netweb's inventory and asset expansion and Info Edge's investment-heavy asset growth. The latter's aggregate asset yield can decline even when operating cash tracks profit.
- The forest supplied distinct leads in Suven's large loss relative to revenue and Tips' high operating cash. PDS remains unresolved. A high novelty score can describe strong cash generation. Evidence does not support reserving review slots for ML.
- Cash residuals led to PTC and SML Isuzu. At PTC, observed CFO/assets was −5.7% against fitted +14.2%, with 373.09 crore absorbed by receivables. At SML, higher inventory and trade balances absorbed cash even though both receivable fields were missing from the dataset. TBO Tek needs a statement before interpretation.
- Godrej Properties and Black Box merit follow-up because cash remained negative despite improvement. Construction inventory and contract cycles matter. Manorama's pattern remains unverified. Repetition and deterioration must be displayed separately.
- The quality stratum includes ITC's historical inconsistency, Valor's low-sales margin and Sonata's tiny inventory base. [Valor note 29 p150](https://nsearchives.nseindia.com/annual_reports/AR_26084_DBREALTY_2023_2024_06092024212930.pdf#page=150) includes 61,480.39 lakh of investment disposal gains. Sonata's inventory doubled from two to four lakh, immaterial beside revenue. Its actual cash bridge is more informative.
- MRF and Triveni are lower-ranked comparisons with matching core lines. Their trade inputs are incomplete and normality is unproven. Both remain inconclusive for a financial concern.

Fifteen of 18 had at least one broad review flag including missing optional fields, tiny bases, unavailable sources, quality selection, scope or comparative limitations. Only three entirely lacked usable sources. Broad flags do not imply 15 incorrect records. No fraud precision, default rate or population inference follows.

## D. Final financial features

The [dictionary](FINAL_FEATURE_DICTIONARY.md) and [feature decisions](results/final_feature_classification.csv) classify all 26 features. Screen with revenue growth, net profit margin, asset growth, CFO/closing assets and accruals. Use asset turnover for expected cash and current receivables growth, inventory growth and their two revenue gaps for specialized displays. Retain eight descriptive and eight exploratory measures. Seven unsupported measures remain deferred. No borrowing proxy or synthetic interest expense was constructed.

The 1,082-row, 335-issuer release retains all research versions. F1 passes the proposed provisional gate on 1,029 observations and 325 firms after quality and known edition holds. This mask is a design sensitivity and has not been re-evaluated as a trained panel. The experimental F5 panel had 664 rows and 234 companies. We could recompute 22 trade and 19 inventory gaps from common-document columns, including missing and disputed extractions. Only nine trade and twelve inventory gaps meet the proposed module gates. Six records pass both, five also pass the core screen. That subset is for case demonstration, too small to train a separate model. Do not silently broaden it or extrapolate from it.

![Source comparisons](figures/working_capital.png)

A source amount missing from the panel is a recovery candidate, not permission to insert it unreviewed. Working capital is meaningful at Black Box, where stock rose from 17.30 to 35.45 crore despite modest sales growth. For issuers without comparable current buckets, display the absence reason. Review contracts, seasonality, measurement changes and base sensitivity before promoting a gap.

## E. Statistical and ML architecture

Use empirical directional tails for priority, directional Z maximum and mean for explanations, and MAD, quartiles and two-sided deviations as context. On the reused F1 chronological synthetic benchmark Tail had AP .232 and AUC .712, Z maximum .236 and .706, and signed IF .207 and .677. These ranks cannot estimate fraud probability. Ridge with turnover is the cash diagnostic, with MAE .056 and R² .188. Receivables and inventory Huber residuals remain research aids until verified input coverage expands. Keep signed Isolation Forest as an optional disagreement view. No reserved ML quota, blended score, LOF, SVM or PCA in the essential release.

The original F5 Z gain of .032 depended on targeted balance shocks. On the six inherited scenarios alone AP fell .030. No original metric was recalculated against a selectively corrected test set. Persistence provides context. The original histories support 236 companies with two consecutive years, 140 with three, 82 with four and 50 with five. In synthetic pairs, persistence increased AP from .396 to .422 but recall at 20 fell. Show movements and repeats, reset at gaps and do not require a persistence flag.

See [model specification](FINAL_MODEL_SPECIFICATION.md) for training windows, parameters, directions, peer fallback and explanation boundaries.

## F. Product scope

The prototype supports financial analysts, accountants, credit analysts, equity researchers and investigators in deciding what to check. The analyst chooses a release and fiscal period, checks coverage, filters a configurable queue, opens a company, compares eligible ratios with history and peers, checks model explanations and source lines and records a disposition. Source conflicts go to a separate quality queue. Begin with a 20-record review budget, adjustable to 5, 10 or 50. The reported 8.9% synthetic top-20 recall is not comprehensive coverage.

Essential modules are market overview, company explorer, anomaly intelligence, quality centre, investigation workspace and a frozen research evaluation view. Optional additions include watchlists and interactive disagreement views. See [scope](FINAL_PROJECT_SCOPE.md), [workflow](PRODUCT_WORKFLOWS.md) and [six walkthroughs](results/virtual_workflow_examples.md).

## G. Technical architecture

Use an offline Python batch with pandas, NumPy, SciPy and scikit-learn. Store versioned analytical data in Parquet and query via DuckDB. Keep mutable case and note state in SQLite. Serve a local React, TypeScript, Tailwind and Plotly.js client from a single FastAPI/Pydantic process. Precompute explanations and ranks, keep source links and hash checks, never fit on request. Expose immutable analytical reads separately from analyst writes. The [architecture proposal](SYSTEM_ARCHITECTURE.md) defines entities, contracts, release validation, failure handling and the data flow. No application components were built.

## H. Implementation roadmap

The [eight-stage plan](IMPLEMENTATION_ROADMAP.md) estimates 31–46 focused student days for versioned data contracts, financial analytics, statistical and ML processing, investigation logic, API and storage, analyst client, integrated testing and the local demo. Each stage has dependencies, risks and acceptance tests. Begin only after reviewing this branch and approving Phase 1.

## I. Remaining limitations

Coverage is retrospective and restricted to a selected non-financial universe. Source-backed checks were targeted, include comparative columns and have uneven evidence quality. The sample has no adjudicated outcome labels, complete contemporaneous filing history or certainty about restatement scope. Operating history is short for many companies. Synthetic interventions simplify accounting and reuse a previously examined period. Review budgets and usability assumptions need observation. No external release, real-time prediction or commercial deployment is authorized.

The [test log](results/test_results.txt) documents 14 automated checks. They verify programmatic consistency, hashes, local PDF page bounds, formula changes and case coverage. They cannot validate human transcription, current remote availability or the financial merits of a judgment. Use [README](README.md) for offline replay and [checkpoint](CHECKPOINT.md) for pending work.

## J. Final decision

**Proceed with option 3.** Five ratios repeatedly led to interpretable questions, and the data errors themselves demonstrate why source review belongs in the product. Specialized comparisons require explicit per-record admission. Missing debt and interest definitions need not delay an investigation prototype. Before implementation, confirm the provisional core policy, evidence permissions, reviewer budget and use of the IFRS/Ind AS statement perimeter in each display. No further broad feasibility phase is recommended.
