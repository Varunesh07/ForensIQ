# Phase 0C.1 checkpoint

Stopped after preliminary local feature recovery. All new files are under feasibility/phase_0c1. No acquisition, model fitting, issuer investigation or change to prior research.

## Completed

- Checked both Phase 0B manifests. Pinned nine inputs in results/inputs.csv. Rechecked input hashes after processing.
- Used 1,082 standalone observations from 335 companies in B5_PAT_v1. Kept both ITC PAT changes as a diagnostic scenario, including FY2026 based on an indexed extract. See pat_changes.csv. The original model baseline remains matrix.csv.
- Recalculated 17 existing measures including the five core features and added nine formulas. Compared unchanged measures with Phase 0A.1 higher-quality values. Recomputed PAT-dependent ratios, including cash conversion after the former zero PAT changed. No missing-value fills.
- Saved extended.csv, dictionary.csv, coverage.csv and 28,132 decisions in feature_checks.csv. Input amounts are INR crore. Measures are fractions or multiples except receivable days and their change. Equity/assets measures capital structure, not debt. Asset turnover and margin mechanically determine ROA.
- Preserved input_cells.csv and field_support_0a1.csv before the PAT overlay. Joined local Phase 0B verification, case and follow-up ledgers. No new financial source adjudication.
- Saved three complete eight-feature panels and screened subsets. See panels.csv. Liquidity 683/635, capital 769/707, exploratory working capital 664/579. These overlap. Do not add their counts.
- verify.py passed input and output hashes, row IDs, decision counts, coverage, financial identities and panel membership.

## Reliability and blockers

Coverage is within B5 only. Higher eligibility follows Phase 0A.1 field gates, applicable prior feature masks and positive denominators. New lagged asset turnover uses the same pair of asset balances as B5 asset growth. Screened files exclude scope reviews, explicit later-source exposure in selected inputs and denominators below 0.1% of closing assets. They retain manual status, PAT overrides and possible zero placeholders. They are retrospective, without verified filing availability dates.

all_inputs_supported counts available observations whose every input has an inherited verification flag, a matching Phase 0B original-edition check against the same value, or a documented PAT override. This includes transcriptions and comparative corrections. It is neither a fresh PDF review nor an accuracy rate. Zero inputs are flagged separately. No row has full input support for ROE, PBT margin or finance costs/sales.

See source_gaps.csv for seven withheld measures. Joint field counts cover current-year inputs only. Borrowings may omit maturities or leases. Finance costs do not isolate interest. Receivable days use closing trade receivables and total operating sales. Inventory applicability, maturity buckets, factoring, and capex scope remain unresolved. Positive signed capex was excluded.

## Pending and exact continuation

1. From D:\ForensIQ run the read-only check below. Stop on a mismatch and compare results/inputs.csv and results/manifest.csv before rebuilding.

~~~powershell
python -I -B feasibility/phase_0c1/verify.py
~~~

2. Review results/coverage.csv and results/source_gaps.csv. Filter feature_checks.csv on zero_inputs, input_future, small_base, pat_override and scope_review. Join by id to extended.csv and use symbol, year and field in input_cells.csv. Consult phase_0a1/revised_feature_dictionary.md for inherited definitions.
3. Pending further authorization, prioritize evidence for equity, current subtotals, receivables, inventory and finance-cost classifications. Reconcile debt notes, EBIT and pure interest before enabling debt or coverage measures. Preserve unresolved cells as missing. No broad source search or external retrieval has been performed.
4. If regeneration is requested, preserve this directory first. The following offline command overwrites only this phase's generated tables. Follow with verify.py.

~~~powershell
python -I -B feasibility/phase_0c1/recover.py
~~~

No subsequent phase has started.
