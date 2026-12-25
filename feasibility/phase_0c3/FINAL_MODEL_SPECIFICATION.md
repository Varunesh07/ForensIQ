# Analytical contract

These are proposed offline components. The decisions in results/final_model_roles.csv apply to the student prototype. Use versioned batch outputs and separate diagnostic views. The original benchmarks remain archived. New masks do not inherit their performance guarantees.

## Screening

For a frozen research replay use standalone FY2018–22 training observations, FY2023 validation and FY2024–26 comparison. A future batch must freeze earlier eligible observations by actual filing date, version and basis before inspecting the evaluation period. If publication dates are unavailable display retrospective only. Use no future period for a reference, fill or carry-forward. Require all five ratios for the primary order. Partial cases go to quality review with descriptive values only.

For input x and n training observations, let L and U count values strictly below and at or below x. The signed empirical deviation is (L+U+1)/(n+1) − 1. Reverse sign for low operating cash yield. Keep only positive oriented deviations and take their maximum. The other positive tails flag fast growth, high margin, expansion or high accruals for explanation. High profit alone does not establish weakness. Show raw values, training median and 10th–90th percentiles. Tied extremes are common. Show the tie count and sort exact ties by stable observation ID for capacity, without implying finer financial confidence.

Compute signed Z as (x − mean)/sample SD. Report maximum and mean of oriented positive parts separately. Also show the opposite direction and optional max absolute Z. Modified Z uses median and 1.4826 MAD, falling back to IQR/1.349. IQR excess is distance beyond a quartile divided by IQR. Flag a degenerate reference and fall back to pooled dispersion. Suppress a still-degenerate component in the prototype. Historical replay retains archived scale conventions.

Peer context uses training-only industry medians and quartiles with 25 observations and eight distinct issuers minimum. Otherwise label pooled context, display support and never imply an industry comparison. Group composition and cycles can differ. Industry means were weaker than pooled directional scores. No narrow cohort inference.

## Cash and working capital

RidgePlus predicts CFO/closing assets from operating revenue growth, asset growth, net margin and asset turnover. Transform each predictor with signed log(1 + abs(x)/0.1), center on training median and divide by training IQR. Ridge alpha 5 with intercept. Keep CFO-derived values, conversion and accruals out of predictors. Display actual, expected, median comparator and residual actual minus expected. A negative residual prompts a cash bridge. F1 holdout MAE 0.0561 and R² 0.188 leave considerable unexplained variation. Refit only for an approved new batch. Suppress claims on out-of-support inputs.

Working-capital gaps use current customer receivables or inventory growth less operating sales growth. Require both dates and both revenue values checked, comparable and stable. Positive gaps trigger a question about collections or demand. Show working-capital cash flow movements separately. Huber experiments use sales growth alone and positive residuals for each balance growth. Compare with median. No gap enters its own prediction. Keep Huber and asset expansion residuals secondary given weak predictive fits. No automatic score bonus.

## Historical context and ML

One adjacent prior year supports changes in margin, CFO yield, turnover and applicable liquidity. Two negative CFO years, repeated positive accruals and consecutive declines are different flags. Where three consecutive prior observations exist, compare with the last three to five using median, percentile, pairwise median trend and EWMA alpha 0.5. Reset at gaps and scope breaks. Two-year cash AP improved on injected pairs while recall at 20 fell. Avoid compulsory persistence filters.

Signed Isolation Forest is a secondary research view using training asinh scales, 128 trees, up to 128 samples, all five features, seed 19027 and negative score_samples. Explain median-replacement score changes and observed values. Changing one ratio may break identities. Never infer causality or reserve compulsory slots. LOF, SVM and PCA remain deferred. Preserve model, transform, training membership, input hash and software version.

## Review rules

Source conflict, failed reconciliation, tiny denominators, missing required fields and known wrong extraction route to a separate queue. Mark unverified eligible values provisional. Hold comparative repairs outside clean results. Distinguish fixed-model score comparisons from retraining. Offer 5, 10, 20 or 50 records. The default 20 is a convenience. Tail recall at 20 was 8.93% in synthetic tests. Replacing five slots with IF reduced chronological recall from about 9.0% to 8.36% under seeded tie handling. Do not average incompatible methods or interpret unchanged records as verified negatives.
