"""Numerical replay of the original F1 chronological real-observation benchmark."""
from pathlib import Path
import numpy as np
import pandas as pd

from ..data_catalog import CORE, dataset_path
from .scoring import METHODS, score_reference
from .historical import historical_indicators

ARCHIVE = {
    "rankings": "feasibility/phase_0c2/results/real_anomaly_rankings.csv",
    "deviations": "feasibility/phase_0c2/results/statistical_deviations.csv",
    "history": "feasibility/phase_0c2/results/deterioration_analysis.csv",
}
RTOL = ATOL = 1e-9


def historical_replay(root):
    """No synthetic trials or model selection; compare saved F1 test scores."""
    f1 = pd.read_csv(dataset_path("f1",root))
    matrix = pd.read_csv(dataset_path("pat_matrix",root)).set_index("id")
    train = f1.loc[f1.time.eq("train")].copy()
    test = f1.loc[f1.time.eq("test")].copy()
    # Archived experiment.simulate recomputed the real test rows before scoring;
    # use the exact operations rather than the precomputed feature CSV floats.
    amounts = matrix.loc[test.id].reset_index(drop=True)
    test = test.reset_index(drop=True)
    test["sales_growth"] = amounts.revenue_from_operations / amounts.prev_sales - 1
    test["asset_growth"] = amounts.total_assets / amounts.prev_assets - 1
    test["net_margin"] = amounts.profit_for_year / amounts.revenue_from_operations
    test["ocf_assets"] = amounts.cfo / amounts.total_assets
    test["accruals"] = (amounts.profit_for_year-amounts.cfo)/((amounts.total_assets+amounts.prev_assets)/2)
    actual, details = score_reference(train,test,reference_id="archived_F1_time_2018_22",legacy=True)
    saved = pd.read_csv(Path(root)/ARCHIVE["rankings"])
    saved = saved.loc[saved.config.eq("F1") & saved.design.eq("time") & saved.part.eq("test") & saved.model.isin(METHODS)]
    old_details = pd.read_csv(Path(root)/ARCHIVE["deviations"])
    result=[]
    scores=actual.set_index("id")
    mapping={"Tail":"empirical_signed","Zmax":"z","Zmean":"z","Ztwo":"z","MAD":"mad_z","IQR":"iqr_deviation","Peer":"peer_deviation"}
    reference_columns={"Tail":("median","iqr_scale"),"Zmax":("reference_mean","z_scale"),
                       "Zmean":("reference_mean","z_scale"),"Ztwo":("reference_mean","z_scale"),
                       "MAD":("median","mad_scale"),"IQR":("median","iqr_scale"),"Peer":("peer_median","peer_scale")}
    for method in METHODS:
        expected=saved.loc[saved.model.eq(method)].set_index("id")
        if not expected.index.is_unique or set(expected.index)!=set(scores.index):
            raise ValueError(f"{method}: archived real ID set mismatch")
        expected=expected.reindex(scores.index)
        a=scores[method].to_numpy();b=expected.score.to_numpy()
        matches=np.isclose(a,b,rtol=RTOL,atol=ATOL)
        # Original recorded ranks use ordinal order of the archived test rows.
        order=np.argsort(-a,kind="stable")
        ordinal=np.empty(len(a),int);ordinal[order]=np.arange(1,len(a)+1)
        rank_match=ordinal==expected["rank"].to_numpy()
        # Floating arithmetic can reorder ties. Check the archived ordering
        # against the new score, allowing only tolerance-equivalent tie swaps.
        archived_order=np.argsort(expected["rank"].to_numpy(),kind="stable")
        ranked_scores=a[archived_order]
        inversions=(ranked_scores[1:]>ranked_scores[:-1]) & ~np.isclose(ranked_scores[1:],ranked_scores[:-1],rtol=RTOL,atol=ATOL)
        old=old_details.loc[old_details.model.eq(method)].set_index(["id","feature"])
        new=details.set_index(["id","feature"])
        if not old.index.is_unique or set(old.index)!=set(new.index):
            raise ValueError(f"{method}: archived detail ID set mismatch")
        old=old.reindex(new.index)
        feature_match=np.isclose(new[mapping[method]],old.deviation,rtol=RTOL,atol=ATOL)
        center,scale=reference_columns[method]
        detail_match=(np.isclose(new[center],old.reference,rtol=RTOL,atol=ATOL)
                      & np.isclose(new[scale],old.scale,rtol=RTOL,atol=ATOL)
                      & np.isclose(new.value,old.value,rtol=RTOL,atol=ATOL)
                      & np.isclose(new.q10,old.q10,rtol=RTOL,atol=ATOL)
                      & np.isclose(new.q90,old.q90,rtol=RTOL,atol=ATOL))
        result.append(dict(method=method, rows=len(a), score_matches=int(matches.sum()),
                           score_mismatches=int((~matches).sum()), max_abs_difference=float(np.max(abs(a-b))),
                           ordinal_rank_matches=int(rank_match.sum()),
                           rank_order_inversions_excluding_tolerance_ties=int(inversions.sum()),
                           feature_rows=len(new), feature_deviation_matches=int(feature_match.sum()),
                           feature_deviation_mismatches=int((~feature_match).sum()),
                           reference_detail_matches=int(detail_match.sum()),reference_detail_mismatches=int((~detail_match).sum())))
    return pd.DataFrame(result)


def historical_indicator_replay(root):
    """Replay supported historical indicators on the original ungated panel."""
    original = pd.read_csv(dataset_path("extended", root)).assign(core_eligible=True)
    features = list(CORE) + ["asset_turnover", "current_ratio"]
    masks = original[["id", *features]].melt(id_vars="id", var_name="feature", value_name="value")
    masks["eligible"] = np.isfinite(masks.value)
    actual = historical_indicators(original, masks).set_index("id")
    archived = pd.read_csv(Path(root)/ARCHIVE["history"]).set_index("id")
    if not archived.index.is_unique or set(actual.index) != set(archived.index):
        raise ValueError("Archived historical observation IDs differ")
    archived = archived.reindex(actual.index)
    columns = ["prior_consecutive", "margin_drop", "cash_drop", "efficiency_drop", "liquidity_drop",
               "repeated_negative_cash", "repeat_positive_accruals", "prior_cash", "persistent_cash_score",
               "cash_declines", "cash_below_median", "cash_lower_tail", "cash_prior_slope", "cash_below_ewma"]
    result = []
    for field in columns:
        a = actual[field].to_numpy(dtype=float, na_value=np.nan)
        b = archived[field].to_numpy(dtype=float, na_value=np.nan)
        comparable = np.isfinite(a) & np.isfinite(b)
        matches = np.isclose(a,b,rtol=RTOL,atol=ATOL,equal_nan=True)
        result.append(dict(indicator=field, comparable=int(comparable.sum()),
                           matches=int((matches & comparable).sum()), mismatches=int((~matches).sum()),
                           max_abs_difference=float(np.max(abs(a[comparable]-b[comparable]))) if comparable.any() else None))
    return pd.DataFrame(result)
