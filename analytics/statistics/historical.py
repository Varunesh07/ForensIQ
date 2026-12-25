"""Consecutive-year financial context without future observations."""
import numpy as np
import pandas as pd

from ..data_catalog import CORE
from .scoring import validate_observations, rank_candidates


def _number(row, feature, allowed):
    if allowed is not None and not allowed.get((row.id, feature), False):
        return np.nan
    x = getattr(row, feature, np.nan)
    return float(x) if pd.notna(x) and np.isfinite(x) else np.nan


def historical_indicators(extended, eligibility, scores=None):
    """Reset a chain at missing fiscal years, withheld scope or quality failures.

    Annual top-20 membership, when supplied, is frozen-reference retrospective
    prioritization within that fiscal year. Repetition is context only.
    """
    validate_observations(extended)
    if eligibility.duplicated(["id", "feature"]).any():
        raise ValueError("Duplicate historical feature eligibility")
    masks = eligibility.set_index(["id", "feature"]).eligible.to_dict()
    annual = {}
    if scores is not None:
        for year, group in scores.groupby("fy_end_year"):
            ranked = rank_candidates(group)
            annual.update(ranked.set_index("id").top_20.to_dict())
    output = []
    for (symbol, basis), group in extended.sort_values(["symbol", "basis", "fy_end_year"]).groupby(["symbol", "basis"], sort=True):
        chain = []
        for row in group.itertuples():
            eligible = pd.notna(row.core_eligible) and bool(row.core_eligible) and all(
                np.isfinite(_number(row, f, masks)) for f in CORE)
            if chain and chain[-1].fy_end_year + 1 != row.fy_end_year:
                chain = []
            rec = dict(id=row.id, symbol=symbol, basis=basis, fy_end_year=row.fy_end_year,
                       core_eligible=eligible, prior_consecutive=len(chain) if eligible else 0,
                       history_status="quality_or_scope_withheld" if not eligible else "insufficient_history",
                       previous_id=None, rolling_prior_count=0)
            if not eligible:
                chain = []
                output.append(rec)
                continue
            if chain:
                prior = chain[-1]
                rec.update(previous_id=prior.id, history_status="adjacent_prior" if len(chain)<3 else "rolling_history",
                           prior_cash=prior.ocf_assets, repeated_negative_cash=max(prior.ocf_assets,row.ocf_assets)<0,
                           repeat_positive_accruals=min(prior.accruals,row.accruals)>0,
                           persistent_cash_score=-max(prior.ocf_assets,row.ocf_assets),
                           cash_declines=0)
                for f in CORE:
                    rec[f"{f}_change"] = getattr(row,f)-getattr(prior,f)
                for feature, alias in (("net_margin","margin_drop"),("ocf_assets","cash_drop"),
                                       ("asset_turnover","efficiency_drop"),("current_ratio","liquidity_drop")):
                    rec[alias] = _number(prior,feature,masks)-_number(row,feature,masks)
                rec["consecutive_margin_decline"] = rec["margin_drop"] > 0
                for a,b in zip([row]+chain[::-1],chain[::-1]):
                    if a.ocf_assets>=b.ocf_assets:
                        break
                    rec["cash_declines"] += 1
                if prior.id in annual and row.id in annual:
                    rec["repeated_top20_annual_tail"] = bool(annual[prior.id] and annual[row.id])
            if len(chain)>=3:
                past=np.array([r.ocf_assets for r in chain[-5:]],dtype=float)
                years=np.array([r.fy_end_year for r in chain[-5:]],dtype=float)
                slopes=[(past[j]-past[i])/(years[j]-years[i]) for i in range(len(past)) for j in range(i+1,len(past))]
                rec.update(rolling_prior_count=len(past), cash_prior_median=np.median(past),
                           cash_below_median=np.median(past)-row.ocf_assets,
                           cash_lower_tail=(past>row.ocf_assets).mean(),
                           cash_prior_slope=np.median(slopes),
                           cash_prior_ewma=pd.Series(past).ewm(alpha=.5,adjust=False).mean().iloc[-1])
                rec["cash_below_ewma"]=rec["cash_prior_ewma"]-row.ocf_assets
            output.append(rec)
            chain.append(row)
    return pd.DataFrame(output).sort_values("id").reset_index(drop=True)
