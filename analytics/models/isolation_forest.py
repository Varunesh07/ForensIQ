"""Approved secondary signed Isolation Forest and median-replacement diagnostics."""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from ..data_catalog import CORE
from .preprocessing import Preprocessor, fit_preprocessor

IF_FEATURES = tuple(CORE)
IF_SEED = 19027
IF_TREES = 128
IF_MAX_SAMPLES = 128


@dataclass
class IsolationModel:
    preprocessing: Preprocessor
    estimator: IsolationForest

    def score(self, frame):
        transformed = self.preprocessing.transform(frame)
        raw = self.estimator.score_samples(transformed)
        return pd.DataFrame({"if_raw_score": raw, "if_anomaly_score": -raw}, index=frame.index)

    def diagnostic(self, frame):
        """Fixed-model one-feature replacement, not a causal financial explanation."""
        transformed = self.preprocessing.transform(frame)
        original = -self.estimator.score_samples(transformed)
        rows = []
        for j, feature in enumerate(self.preprocessing.features):
            modified = transformed.copy()
            modified[:,j] = self.preprocessing.transformed_median[j]
            replaced = -self.estimator.score_samples(modified)
            rows.append(pd.DataFrame({
                "id": frame.index, "feature": feature, "observed_value": frame[feature].to_numpy(),
                "transformed_observed_value": transformed[:,j],
                "training_transformed_median": self.preprocessing.transformed_median[j],
                "training_raw_median": self.preprocessing.raw_median[j],
                "original_anomaly_score": original, "replacement_anomaly_score": replaced,
                "median_replacement_impact": original-replaced,
                "diagnostic_only": True, "financial_identity_warning": True,
            }))
        return pd.concat(rows, ignore_index=True).sort_values(["id", "feature"]).reset_index(drop=True)


def fit_isolation(frame):
    preprocessing = fit_preprocessor(frame, IF_FEATURES, "signed_asinh")
    values = preprocessing.transform(frame)
    model = IsolationForest(n_estimators=IF_TREES, max_samples=min(IF_MAX_SAMPLES,len(frame)),
                            random_state=IF_SEED)
    return IsolationModel(preprocessing, model.fit(values))


def rank_isolation(scores):
    if not scores.index.is_unique:
        raise ValueError("Duplicate Isolation Forest observation identity")
    ranked = scores.rename_axis("id").reset_index().sort_values(
        ["if_anomaly_score","id"], ascending=[False,True]).copy()
    ranked["if_rank"] = np.arange(1,len(ranked)+1)
    ranked["if_tie_count"] = ranked.groupby("if_anomaly_score").id.transform("size")
    for k in (5,10,20,50):
        ranked[f"if_top_{k}"] = ranked.if_rank.le(k)
    return ranked.reset_index(drop=True)
