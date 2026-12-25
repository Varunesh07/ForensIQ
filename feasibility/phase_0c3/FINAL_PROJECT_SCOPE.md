# ForensIQ India • Final prototype scope

## Decision

Proceed with five-ratio statistical screening and narrowly validated specialty views. The system helps an analyst decide which statement lines to inspect, which explanation is plausible and what evidence to request. It preserves different versions of reported numbers and the analyst's reasoning. It does not decide whether an issuer is trustworthy.

The scope is historical standalone statements for the non-financial Indian issuers in this research snapshot, not the whole listed market. Financial analysts can investigate earnings and cash, credit analysts can ask about liquidity subject to source limitations, equity researchers can distinguish funding events from operating change, and accountants and investigators can reconcile extraction differences.

## Essential experience

- Market overview with fiscal filters, observations and unique issuers, industry coverage and separate financial and quality queues. Show denominators before and after exclusions.
- Company explorer with raw and corrected figures in INR crore, original printed units, annual ratios and gaps in history. Show unsupported values as unavailable with reasons. Include source-gated working-capital comparisons and labelled pooled references where peers are sparse.
- Anomaly investigation with tail priority, signed Z magnitudes, actual versus fitted cash, historical context, traceable input rows and financial questions. A company may have multiple categories but consumes one queue slot per selected fiscal observation.
- Quality centre with missing fields, failed evidence, source pages, statement scope, corrections, restatement vintages and denominator warnings. No source link implies no verification.
- Investigation workspace with review status, notes, reason for disposition and unresolved questions. Keep notes separate from immutable statements.
- Research view showing original synthetic experiments, matched panels, feature definitions, stability and limitations. Label experimental outputs distinctly.

Every alert carries observation ID, issuer, period, basis, category, inputs and units, reference and support, method and version, score and rank where applicable, signed interpretation, quality status, evidence link or absence reason, limitations and a follow-up question. Quality items carry a rule and severity instead of a financial score. Alert definitions and module priorities live in results/final_alert_categories.csv and results/prototype_capability_matrix.csv.

## Boundaries

A watchlist, additional charts, robust context, liquidity and experimental disagreement explorer are optional. Live ingestion, multiple users, online fitting and production deployment are deferred. No trading, fraud, default, regulatory compliance or lending decisions. No probability or composite risk score. No unsupported credit-sales, debt or interest proxies. No generalization from these selected cases to an industry.

Prototype acceptance requires a traceable path from an alert to its source and a saved review, honest missing-data behavior, a repeatable batch, an explanation of the model's limitations and a successful replay of the walkthroughs. Validate usability and budget assumptions with actual reviewers before describing analyst productivity benefits.
