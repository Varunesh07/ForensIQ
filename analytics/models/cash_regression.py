"""Approved RidgePlus conditional cash yield and training median comparator."""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

from .preprocessing import Preprocessor, fit_preprocessor

CASH_TARGET = "ocf_assets"
CASH_FEATURES = ("sales_growth", "asset_growth", "net_margin", "asset_turnover")
RIDGE_ALPHA = 5.0


def median_baseline(actual: pd.Series, training_median: float) -> pd.DataFrame:
    if actual.name != CASH_TARGET or not np.isfinite(training_median) or not np.isfinite(actual.to_numpy(dtype=float,na_value=np.nan)).all():
        raise ValueError("Median cash comparison requires finite observed ocf_assets")
    return pd.DataFrame({"median_cash_prediction": training_median,
                         "median_cash_residual": actual-training_median,
                         "median_weak_cash_score": training_median-actual},index=actual.index)


@dataclass
class CashModel:
    preprocessing: Preprocessor
    estimator: Ridge
    training_median: float

    def score(self, predictors, actual, *, suppress_out_of_support=True):
        if not actual.index.equals(predictors.index) or actual.name != CASH_TARGET:
            raise ValueError("Observed cash target must be aligned and named ocf_assets")
        actual_values = actual.to_numpy(dtype=float, na_value=np.nan)
        if not np.isfinite(actual_values).all():
            raise ValueError("Actual cash yield must be finite for residual evaluation")
        transformed = self.preprocessing.transform(predictors)
        raw = self.estimator.predict(transformed) if len(transformed) else np.empty(0)
        support = self.preprocessing.support(predictors)
        within = support.all(axis=1)
        # Expose the raw model output for reproducibility; never prioritize
        # extrapolated residuals in the application.
        supported_prediction = raw if not suppress_out_of_support else np.where(within,raw,np.nan)
        residual = actual_values - supported_prediction
        unsupported = pd.Series(["|".join(support.columns[~flags]) for flags in support.to_numpy()],
                                index=predictors.index,dtype="string")
        result = pd.DataFrame({
            "actual_cash_yield": actual_values,
            "ridge_raw_prediction_diagnostic": raw,
            "ridge_expected_cash_yield": supported_prediction,
            "ridge_cash_residual": residual,
            "ridge_weak_cash_score": -residual,
            "ridge_within_training_support": within,
            "ridge_unsupported_predictors": unsupported,
            "ridge_prediction_eligible": within if suppress_out_of_support else True,
        },index=predictors.index)
        return result.join(median_baseline(actual,self.training_median))


def fit_cash(predictors, target):
    if target.name != CASH_TARGET or not predictors.index.equals(target.index):
        raise ValueError("RidgePlus target must be aligned reported ocf_assets")
    y = target.to_numpy(dtype=float,na_value=np.nan)
    if not np.isfinite(y).all():
        raise ValueError("RidgePlus target must be finite")
    # The exact predictor order excludes accruals, OCF margin and all cash-derived fields.
    preprocess = fit_preprocessor(predictors,CASH_FEATURES,"signed_log_robust")
    estimator = Ridge(alpha=RIDGE_ALPHA,fit_intercept=True).fit(preprocess.transform(predictors),y)
    return CashModel(preprocess,estimator,float(np.median(y)))
