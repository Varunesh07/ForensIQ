"""Vectorized arithmetic for the 26 approved financial features.

Current and prior inputs must be aligned on an observation ID and come from
comparable fiscal periods and the same reporting basis. Amounts are INR crore.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

from ..data_catalog import CORE, FEATURES
from .registry import S, P, A, C, E, CA, CL, R, I, K, T, F, REQUIRED_FIELDS


@dataclass
class Calculations:
    values: pd.DataFrame
    small_base: pd.DataFrame
    reason: pd.DataFrame


def _finite(series):
    return pd.Series(np.isfinite(series.to_numpy(dtype=float, na_value=np.nan)), index=series.index)


def safe_ratio(numerator: pd.Series, denominator: pd.Series) -> pd.Series:
    """Positive finite denominator, finite signed numerator, and null otherwise."""
    valid = _finite(numerator) & _finite(denominator) & denominator.gt(0)
    result = numerator.where(valid).div(denominator.where(valid))
    return result.where(_finite(result))


def calculate_extended(current: pd.DataFrame, prior: pd.DataFrame) -> Calculations:
    """Calculate arithmetic candidates, validity reasons and small-base flags.

    Quality and source-evidence gates are applied separately. A small positive
    denominator produces a candidate value and a flag, preserving research replay.
    """
    if not current.index.is_unique or not prior.index.is_unique or not current.index.equals(prior.index):
        raise ValueError("Current and prior amounts must have identical unique observation indices")
    current = current.reindex(columns=REQUIRED_FIELDS).astype(float)
    prior = prior.reindex(columns=REQUIRED_FIELDS).astype(float)
    index = current.index
    values, small, reasons = {}, {}, {}
    s, p, a, c, e, ca, cl, r, i, k, t, f = (current[x] for x in (S, P, A, C, E, CA, CL, R, I, K, T, F))
    s0, a0, e0, r0, i0 = (prior[x] for x in (S, A, E, R, I))
    avg_assets = (a + a0) / 2
    avg_equity = (e + e0) / 2

    def record(name, value, bases, invalid=None, invalid_reason="nonpositive_base"):
        value = value.where(_finite(value))
        if invalid is not None:
            value = value.mask(invalid)
        smallest = pd.concat(bases, axis=1).min(axis=1, skipna=False)
        values[name] = value
        small[name] = value.notna() & a.gt(0) & smallest.lt(0.001 * a)
        reason = pd.Series("available", index=index, dtype="string")
        reason.loc[value.isna()] = "missing_input"
        bad_base = pd.concat([base.le(0) for base in bases], axis=1).any(axis=1)
        reason.loc[bad_base & value.isna()] = "nonpositive_base"
        if invalid is not None:
            reason.loc[invalid] = invalid_reason
        reasons[name] = reason

    def ratio(name, numerator, denominator, bases=None, invalid=None, invalid_reason="nonpositive_base"):
        record(name, safe_ratio(numerator, denominator), bases or [denominator], invalid, invalid_reason)

    invalid_assets = a.le(0) | a0.le(0)
    ratio("sales_growth", s - s0, s0)
    ratio("net_margin", p, s)
    ratio("asset_growth", a - a0, a0)
    ratio("ocf_assets", c, a)
    ratio("accruals", p - c, avg_assets, invalid=invalid_assets)
    ratio("ROA", p, avg_assets, invalid=invalid_assets)
    ratio("ROE", p, avg_equity, [avg_equity, e, e0],
          invalid=e.le(0) | e0.le(0), invalid_reason="nonpositive_equity")
    ratio("current_ratio", ca, cl)
    ratio("ocf_margin", c, s)
    ratio("cash_conversion", c, p)
    ratio("receivables_growth", r - r0, r0)
    ratio("inventory_growth", i - i0, i0)
    ratio("receivable_days", 365 * r, s)
    ratio("fcf_margin", c + k, s, invalid=k.gt(0), invalid_reason="capex_sign")
    record("tr_gap", safe_ratio(r, r0) - safe_ratio(s, s0), [r0, s0])
    record("stock_gap", safe_ratio(i, i0) - safe_ratio(s, s0), [i0, s0])
    record("days_change", 365 * (safe_ratio(r, s) - safe_ratio(r0, s0)), [s, s0])
    ratio("asset_turnover", s, avg_assets, invalid=invalid_assets)
    ratio("equity_assets", e, a)
    ratio("nwc_assets", ca - cl, a)
    ratio("ocf_closing_cl", c, cl)
    ratio("pbt_margin", t, s)
    ratio("finance_cost_sales", f, s, invalid=f.lt(0), invalid_reason="finance_cost_sign")
    ratio("capex_sales", -k, s, invalid=k.gt(0), invalid_reason="capex_sign")
    ratio("inventory_assets", i, a)
    ratio("receivables_assets", r, a)
    return Calculations(pd.DataFrame(values, index=index)[list(FEATURES)],
                        pd.DataFrame(small, index=index)[list(FEATURES)],
                        pd.DataFrame(reasons, index=index)[list(FEATURES)])


def calculate_core(current: pd.DataFrame, prior: pd.DataFrame) -> Calculations:
    """Reusable core arithmetic with the same safeguards as the extended engine."""
    result = calculate_extended(current, prior)
    return Calculations(result.values[list(CORE)], result.small_base[list(CORE)], result.reason[list(CORE)])
