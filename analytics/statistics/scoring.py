"""Approved directional scoring with explicit reference support and diagnostics."""
import numpy as np
import pandas as pd

from ..data_catalog import CORE

DIRECTIONS = {feature: -1 if feature == "ocf_assets" else 1 for feature in CORE}
METHODS = ("Tail", "Zmax", "Zmean", "MAD", "IQR", "Ztwo", "Peer")
TRAIN_END = 2022
MIN_PEER_ROWS = 25
MIN_PEER_COMPANIES = 8
VERSION = "phase_1c1_frozen_reference_v1"


def validate_observations(frame):
    keys = ["id", "symbol", "basis", "fy_end_year"]
    if frame[keys].isna().any().any() or frame.id.duplicated().any() or frame.duplicated(keys[1:]).any():
        raise ValueError("Null or duplicate observation identity")
    if not frame.basis.eq("standalone").all():
        raise ValueError("The frozen research contract requires standalone statements")


def select_reference(frame):
    validate_observations(frame)
    if not frame.fy_end_year.between(2018, 2026).all():
        raise ValueError("The frozen reference accepts only FY2018–26")
    finite = np.isfinite(frame[list(CORE)].to_numpy(dtype=float, na_value=np.nan)).all(axis=1)
    eligible = frame.core_eligible.astype(bool) & finite if "core_eligible" in frame else finite
    train = frame.loc[eligible & frame.fy_end_year.between(2018, TRAIN_END)].copy()
    score = frame.loc[eligible & frame.fy_end_year.gt(TRAIN_END)].copy()
    if len(train) < 2:
        raise ValueError("Insufficient eligible chronological training observations")
    return train, score


def describe(values, legacy=False):
    a = pd.Series(values).to_numpy(dtype=float, na_value=np.nan)
    a = np.sort(a[np.isfinite(a)])
    n = len(a)
    if n < 2:
        return {"distribution": a, "n": n, **{k: np.nan for k in
                ("mean", "sd", "raw_sd", "median", "mad", "q10", "q25", "q75", "q90", "iqr", "mad_scale", "iqr_scale")}}
    q10, q25, median, q75, q90 = np.quantile(a, [.1, .25, .5, .75, .9])
    sd = np.std(a, ddof=1)
    mad = 1.4826 * np.median(np.abs(a - median))
    iqr = q75 - q25
    # Numerical resolution relative to reference magnitude, rather than a
    # financial cutoff. Archived replay preserves the original zero convention.
    tolerance = 0.0 if legacy else np.finfo(float).eps * max(1.0, float(np.max(np.abs(a))))
    usable = lambda x: np.isfinite(x) and x > tolerance
    iqr_scale = iqr if usable(iqr) else 1.0 if legacy else np.nan
    mad_scale = mad if usable(mad) else iqr_scale / 1.349
    return dict(distribution=a, n=n, mean=float(np.mean(a)),
                sd=sd if usable(sd) else 1.0 if legacy else np.nan, raw_sd=sd, median=median, mad=mad,
                q10=q10, q25=q25, q75=q75, q90=q90, iqr=iqr, mad_scale=mad_scale, iqr_scale=iqr_scale)


def empirical(value, distribution):
    a = np.asarray(distribution, dtype=float)
    a = np.sort(a[np.isfinite(a)])
    if len(a) < 2 or not np.isfinite(value):
        return np.nan, None, None
    left = int(np.searchsorted(a, value, side="left"))
    right = int(np.searchsorted(a, value, side="right"))
    return (left + right + 1) / (len(a) + 1) - 1, left, right


def _divide(value, center, scale):
    if np.isfinite(value) and np.isfinite(center) and np.isfinite(scale) and scale > 0:
        return (value - center) / scale
    return np.nan


def score_reference(train, targets, *, reference_id, legacy=False):
    """Fit on supplied training rows only; return observation and per-feature scores."""
    validate_observations(train)
    validate_observations(targets)
    if set(train.id) & set(targets.id) or (len(targets) and train.fy_end_year.max() >= targets.fy_end_year.min()):
        raise ValueError("Training and scored observations must be chronologically isolated")
    pooled_groups = {f: train.loc[np.isfinite(train[f].to_numpy(dtype=float, na_value=np.nan))] for f in CORE}
    pooled = {f: describe(pooled_groups[f][f], legacy) for f in CORE}
    groups = {}
    for industry, g in train.groupby("industry", dropna=True, sort=True):
        groups[industry] = {}
        for f in CORE:
            finite = g.loc[np.isfinite(g[f].to_numpy(dtype=float, na_value=np.nan))]
            groups[industry][f] = (finite, describe(finite[f], legacy))
    detail = []
    for row in targets.itertuples():
        for feature in CORE:
            observed = getattr(row, feature)
            x = float(observed) if pd.notna(observed) else np.nan
            ref = pooled[feature]
            group, candidate = groups.get(row.industry, {}).get(feature, (None, None))
            group_size = 0 if group is None else len(group)
            group_companies = 0 if group is None else group.symbol.nunique()
            support = group_size >= MIN_PEER_ROWS and group_companies >= MIN_PEER_COMPANIES
            use_peer = support and candidate["n"] == group_size and np.isfinite(candidate["iqr_scale"]) and candidate["iqr"] > (0 if legacy else np.finfo(float).eps * max(1., abs(candidate["q25"]), abs(candidate["q75"])))
            chosen = candidate if use_peer else ref
            chosen_rows = group if use_peer else pooled_groups[feature]
            fallback = "" if use_peer else "insufficient_industry_support" if not support else "degenerate_industry_dispersion_or_missing_reference"
            tail, left, right = empirical(x, ref["distribution"])
            z = _divide(x, ref["mean"], ref["sd"])
            mad = _divide(x, ref["median"], ref["mad_scale"])
            iqr = _divide(x, np.clip(x, ref["q25"], ref["q75"]), ref["iqr_scale"])
            peer = _divide(x, chosen["median"], chosen["iqr_scale"])
            percentile, _, _ = empirical(x, chosen["distribution"])
            direction = DIRECTIONS[feature]
            detail.append(dict(id=row.id, feature=feature, value=x, reference_id=reference_id,
                direction=direction, reference_n=ref["n"], reference_mean=ref["mean"], reference_sd=ref["raw_sd"],
                z_scale=ref["sd"],
                median=ref["median"], q10=ref["q10"], q25=ref["q25"], q75=ref["q75"], q90=ref["q90"],
                mad=ref["mad"], mad_scale=ref["mad_scale"], iqr=ref["iqr"], iqr_scale=ref["iqr_scale"],
                z=z, mad_z=mad, iqr_deviation=iqr, empirical_signed=tail, tail_left=left, tail_right=right,
                tie_count=None if left is None else right-left, out_of_range=None if left is None else (x < ref["distribution"][0] or x > ref["distribution"][-1]),
                z_directional=max(0., direction*z) if np.isfinite(z) else np.nan,
                z_opposite=max(0., -direction*z) if np.isfinite(z) else np.nan,
                z_two_sided=abs(z), mad_directional=max(0., direction*mad) if np.isfinite(mad) else np.nan,
                mad_two_sided=abs(mad), iqr_directional=max(0., direction*iqr) if np.isfinite(iqr) else np.nan,
                iqr_two_sided=abs(iqr), tail_directional=max(0., direction*tail) if np.isfinite(tail) else np.nan,
                peer_deviation=peer, peer_directional=max(0., direction*peer) if np.isfinite(peer) else np.nan,
                industry_rows=group_size, industry_companies=group_companies, peer_fallback_reason=fallback,
                peer_reference=f"industry:{row.industry}" if use_peer else "pooled",
                peer_reference_n=chosen["n"], peer_reference_companies=chosen_rows.symbol.nunique(),
                peer_reference_first_year=chosen_rows.fy_end_year.min(), peer_reference_last_year=chosen_rows.fy_end_year.max(),
                peer_median=chosen["median"], peer_q25=chosen["q25"], peer_q75=chosen["q75"],
                peer_mid_percentile=(percentile+1)/2, peer_scale=chosen["iqr_scale"],
                sd_degenerate=not np.isfinite(ref["sd"]), mad_fallback=ref["mad"] != ref["mad_scale"],
                mad_degenerate=not np.isfinite(ref["mad_scale"]), iqr_degenerate=not np.isfinite(ref["iqr_scale"]),
                peer_degenerate=not np.isfinite(chosen["iqr_scale"])))
    details = pd.DataFrame(detail)
    if details.empty:
        raise ValueError("No chronological scoring observations")
    by = details.groupby("id", sort=False)
    scores = by.agg(Tail=("tail_directional", "max"), Zmax=("z_directional", "max"),
                    Zmean=("z_directional", "mean"), MAD=("mad_directional", "mean"),
                    IQR=("iqr_directional", "mean"), Ztwo=("z_two_sided", "max"),
                    Peer=("peer_directional", "mean"), Zopposite=("z_opposite", "max"),
                    MADtwo=("mad_two_sided", "max"), IQRtwo=("iqr_two_sided", "max"),
                    tail_components=("tail_directional", "count"), z_components=("z", "count"),
                    mad_components=("mad_z", "count"), iqr_components=("iqr_deviation", "count")).reset_index()
    scores.loc[scores.tail_components.ne(len(CORE)), "Tail"] = np.nan
    complete = pd.Series(np.isfinite(targets[list(CORE)].to_numpy(dtype=float, na_value=np.nan)).all(axis=1), index=targets.id)
    scores.loc[~scores.id.map(complete), list(METHODS)+["Zopposite","MADtwo","IQRtwo"]] = np.nan
    scores = targets[["id", "symbol", "basis", "fy_end_year", "industry"]].merge(scores, on="id", validate="one_to_one")
    scores["reference_id"] = reference_id
    scores["partition"] = np.where(scores.fy_end_year.eq(2023), "validation", "historical_test")
    scores["scoring_version"] = VERSION
    return scores, details


def rank_candidates(scores):
    if scores.id.duplicated().any():
        raise ValueError("Duplicate ranking identity")
    ranked = scores.loc[np.isfinite(scores.Tail)].sort_values(["Tail", "id"], ascending=[False, True]).copy()
    ranked["rank"] = np.arange(1, len(ranked)+1)
    ranked["tie_count"] = ranked.groupby("Tail").id.transform("size")
    ranked["tie_start_rank"] = ranked.groupby("Tail")["rank"].transform("min")
    for budget in (5, 10, 20, 50):
        ranked[f"top_{budget}"] = ranked["rank"].le(budget)
    return ranked.reset_index(drop=True)


def review_queue(scores, budget=20):
    """Choose an approved review capacity without changing score or tie policy."""
    if budget not in (5, 10, 20, 50):
        raise ValueError("Review budget must be 5, 10, 20, or 50")
    return rank_candidates(scores).head(budget)
