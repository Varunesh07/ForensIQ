# Analyst walkthrough

Standalone INR crore, original B5. Rank 1 is most unusual among chronological test rows. Positive weak scores mean below fitted cash. Quality holds take priority. See example_explanations.json for individual source links and all deviations.

## ITC_2025

Hold financial alert. Total profit differs from the issuer statement.

Original scores below are affected by a confirmed extraction error.

Operating cash/assets 19.94% versus Huber 12.35%. Profit less operating cash is INR -1,647.25 crore. Replacing asset_growth alone by its training median changes the forest score by -0.0234. This is a sensitivity check.

Next check — Check the total PAT line, split continuing operations and rebase sales before review.

**inputs INR crore**

revenue_from_operations 74236.07 · profit_for_year 15103.76 · total_assets 84009.2 · cfo 16751.01 · prev_sales 70105.29 · prev_assets 87327.6

**features**

sales_growth 0.05892 · net_margin 0.20346 · asset_growth -0.038 · ocf_assets 0.19939 · accruals -0.01923

**provenance**

basis standalone · status manual · later False · review_scope False · corrected False · qc_flags cross_year_conflict · pages BS:158 PL:159 CF:162 · thin_sales False · other_income_dominates False

**verification**

match 5 · mismatch 1

**training context**

peer_n 44 · peer_local True · peer_sales_growth 0.0577 · peer_net_margin 0.1345 · peer_asset_growth 0.05411 · peer_ocf_assets 0.14911 · peer_accruals -0.01794 · history_n 2 · history_local False · history_sales_growth 0.08088 · history_net_margin 0.09124 · history_asset_growth 0.09581 · history_ocf_assets 0.10195 · history_accruals -0.02428 · median_sales_growth 0.08088 · median_net_margin 0.09124 · median_asset_growth 0.09581 · median_ocf_assets 0.10195 · median_accruals -0.02428

**scores**

Huber_weak {'score': -0.075938144715, 'rank': 461, 'above_cut': False} · IF_signed {'score': 0.408891435665, 'rank': 256, 'above_cut': False} · IQR_risk_mean {'score': 0.07177121893, 'rank': 261, 'above_cut': False} · MAD_risk_mean {'score': 0.269054180681, 'rank': 321, 'above_cut': False} · Tail_risk_mean {'score': 0.143187066975, 'rank': 360, 'above_cut': False} · Z_risk_mean {'score': 0.018408745354, 'rank': 421, 'above_cut': False}

**Huber**

observed 0.19939 · expected 0.12346 · residual 0.07594

**IF score drop at median**

sales_growth -0.00077 · net_margin 0.00424 · asset_growth 0.02342 · ocf_assets 0.0116 · accruals 0.00028

## GRSE_2024

No confirmed mismatch in available checks

Financially valid unusual behaviour — Inventory absorbed INR 106593.65 lakh on p150 while earnings stayed positive

Operating cash/assets -6.90% versus Huber 10.42%. Profit less operating cash is INR 1,064.16 crore. Replacing ocf_assets alone by its training median changes the forest score by -0.0826. This is a sensitivity check.

Next check — Trace ship milestones and subsequent inventory conversion

**inputs INR crore**

revenue_from_operations 3592.6423 · profit_for_year 357.2677 · total_assets 10251.9091 · cfo -706.8934 · prev_sales 2561.1451 · prev_assets 10775.9328

**features**

sales_growth 0.40275 · net_margin 0.09944 · asset_growth -0.04863 · ocf_assets -0.06895 · accruals 0.10121

**provenance**

basis standalone · status pass · later False · review_scope False · corrected False · qc_flags None · pages BS:150 PL:151 CF:152 · thin_sales False · other_income_dominates False

**verification**

match 6

**training context**

peer_n 72 · peer_local True · peer_sales_growth 0.07326 · peer_net_margin 0.06302 · peer_asset_growth 0.09398 · peer_ocf_assets 0.10073 · peer_accruals -0.02653 · history_n 1 · history_local False · history_sales_growth 0.08088 · history_net_margin 0.09124 · history_asset_growth 0.09581 · history_ocf_assets 0.10195 · history_accruals -0.02428 · median_sales_growth 0.08088 · median_net_margin 0.09124 · median_asset_growth 0.09581 · median_ocf_assets 0.10195 · median_accruals -0.02428

**scores**

Huber_weak {'score': 0.173160447232, 'rank': 7, 'above_cut': True} · IF_signed {'score': 0.5697007849, 'rank': 22, 'above_cut': True} · IQR_risk_mean {'score': 0.575197222127, 'rank': 69, 'above_cut': True} · MAD_risk_mean {'score': 1.210724490316, 'rank': 71, 'above_cut': True} · Tail_risk_mean {'score': 0.556120092379, 'rank': 52, 'above_cut': True} · Z_risk_mean {'score': 0.77801919266, 'rank': 30, 'above_cut': True}

**Huber**

observed -0.06895 · expected 0.10421 · residual -0.17316

**IF score drop at median**

sales_growth 0.01402 · net_margin 0.00207 · asset_growth 0.04115 · ocf_assets 0.08265 · accruals 0.03387

## E2E_2025

No confirmed mismatch in available checks

Explained legitimate business event — Preferential issues of INR 40565.63 and 107927.80 lakh help explain balance sheet expansion in the April 17 results p2

Operating cash/assets 3.43% versus Huber 12.55%. Profit less operating cash is INR -40.97 crore. Replacing asset_growth alone by its training median changes the forest score by -0.1061. This is a sensitivity check.

Next check — Bridge the remaining growth to liabilities and check deployment of proceeds

**inputs INR crore**

revenue_from_operations 163.9608 · profit_for_year 47.4943 · total_assets 2580.7416 · cfo 88.4663 · prev_sales 94.4636 · prev_assets 255.2356

**features**

sales_growth 0.7357 · net_margin 0.28967 · asset_growth 9.11121 · ocf_assets 0.03428 · accruals -0.02889

**provenance**

basis standalone · status manual · later False · review_scope False · corrected False · qc_flags None · pages BS:107 PL:108 CF:110 · thin_sales False · other_income_dominates False

**verification**

match 6

**training context**

peer_n 19 · peer_local False · peer_sales_growth 0.08088 · peer_net_margin 0.09124 · peer_asset_growth 0.09581 · peer_ocf_assets 0.10195 · peer_accruals -0.02428 · history_n 0 · history_local False · history_sales_growth 0.08088 · history_net_margin 0.09124 · history_asset_growth 0.09581 · history_ocf_assets 0.10195 · history_accruals -0.02428 · median_sales_growth 0.08088 · median_net_margin 0.09124 · median_asset_growth 0.09581 · median_ocf_assets 0.10195 · median_accruals -0.02428

**scores**

Huber_weak {'score': 0.091200465238, 'rank': 75, 'above_cut': True} · IF_signed {'score': 0.57267419804, 'rank': 19, 'above_cut': True} · IQR_risk_mean {'score': 12.705398697401, 'rank': 3, 'above_cut': True} · MAD_risk_mean {'score': 17.904089152318, 'rank': 3, 'above_cut': True} · Tail_risk_mean {'score': 0.675288683603, 'rank': 19, 'above_cut': True} · Z_risk_mean {'score': 5.839995314973, 'rank': 1, 'above_cut': True}

**Huber**

observed 0.03428 · expected 0.12548 · residual -0.0912

**IF score drop at median**

sales_growth 0.04072 · net_margin 0.00897 · asset_growth 0.10606 · ocf_assets 0.01877 · accruals 0.00318

## NETWEB_2026

Restated comparatives differ from prior original. Rebase before interpreting growth.

Financially valid unusual behaviour — Strong sales and asset growth persists after FIFO to weighted average restatement p9

Operating cash/assets 7.61% versus Huber 10.03%. Profit less operating cash is INR 34.32 crore. Replacing asset_growth alone by its training median changes the forest score by -0.1127. This is a sensitivity check.

Next check — Rebase prior assets to INR 8922.09 million in a comparable series

**inputs INR crore**

revenue_from_operations 2183.563 · profit_for_year 205.816 · total_assets 2254.928 · cfo 171.492 · prev_sales 1149.021 · prev_assets 893.36

**features**

sales_growth 0.90037 · net_margin 0.09426 · asset_growth 1.5241 · ocf_assets 0.07605 · accruals 0.0218

**provenance**

basis standalone · status pass · later False · review_scope False · corrected False · qc_flags None · pages BS:98 PL:100 CF:101 · thin_sales False · other_income_dominates False

**verification**

match 6

**training context**

peer_n 19 · peer_local False · peer_sales_growth 0.08088 · peer_net_margin 0.09124 · peer_asset_growth 0.09581 · peer_ocf_assets 0.10195 · peer_accruals -0.02428 · history_n 0 · history_local False · history_sales_growth 0.08088 · history_net_margin 0.09124 · history_asset_growth 0.09581 · history_ocf_assets 0.10195 · history_accruals -0.02428 · median_sales_growth 0.08088 · median_net_margin 0.09124 · median_asset_growth 0.09581 · median_ocf_assets 0.10195 · median_accruals -0.02428

**scores**

Huber_weak {'score': 0.024222570201, 'rank': 205, 'above_cut': False} · IF_signed {'score': 0.546942651951, 'rank': 35, 'above_cut': True} · IQR_risk_mean {'score': 2.41009623511, 'rank': 6, 'above_cut': True} · MAD_risk_mean {'score': 3.794511631185, 'rank': 6, 'above_cut': True} · Tail_risk_mean {'score': 0.556120092379, 'rank': 53, 'above_cut': True} · Z_risk_mean {'score': 1.195462308987, 'rank': 8, 'above_cut': True}

**Huber**

observed 0.07605 · expected 0.10027 · residual -0.02422

**IF score drop at median**

sales_growth 0.0556 · net_margin -0.00145 · asset_growth 0.1127 · ocf_assets 0.00337 · accruals -0.00337