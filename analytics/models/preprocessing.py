"""Frozen training-only transformations from the final model contract."""
from dataclasses import dataclass

import numpy as np
import pandas as pd


def feature_array(frame: pd.DataFrame, features: tuple[str, ...]) -> np.ndarray:
    """Validate exact ordered feature schema and finite values."""
    if tuple(frame.columns) != features or not frame.index.is_unique or frame.index.hasnans:
        raise ValueError("Feature ordering, schema or observation identity differs from the model contract")
    values = frame.to_numpy(dtype=float, na_value=np.nan)
    if not np.isfinite(values).all():
        raise ValueError("Model inputs must be finite; no imputation is approved")
    return values


def signed_log(values):
    return np.sign(values) * np.log1p(np.abs(values) / 0.1)


@dataclass
class Preprocessor:
    features: tuple[str, ...]
    mode: str
    center: list[float]
    scale: list[float]
    scale_source: list[str]
    raw_min: list[float]
    raw_max: list[float]
    raw_median: list[float]
    transformed_median: list[float]

    def transform(self, frame):
        values = feature_array(frame, self.features)
        if self.mode == "signed_asinh":
            result=np.arcsinh(values / np.array(self.scale))
        elif self.mode == "signed_log_robust":
            result=(signed_log(values) - np.array(self.center)) / np.array(self.scale)
        else:
            raise ValueError("Unrecognized preprocessing mode")
        if not np.isfinite(result).all():
            raise ValueError("Preprocessing produced non-finite model inputs")
        return result

    def support(self, frame):
        """Per-predictor support flags using the raw training min/max envelope."""
        values = feature_array(frame, self.features)
        return pd.DataFrame((values >= np.array(self.raw_min)) & (values <= np.array(self.raw_max)),
                            index=frame.index, columns=self.features)


def fit_preprocessor(frame, features, mode):
    """Fit only on the caller's frozen training rows."""
    values = feature_array(frame, features)
    if len(values) < 2:
        raise ValueError("At least two finite training observations are required")
    raw_low, raw_med, raw_high = np.percentile(values, [25, 50, 75], axis=0)
    if mode == "signed_asinh":
        # Phase 0C.2 signed transform: scaled MAD, IQR/1.349, then unit fallback.
        mad = 1.4826 * np.median(np.abs(values - raw_med), axis=0)
        iqr = raw_high - raw_low
        scale = np.where(mad > 1e-10, mad, np.where(iqr > 0, iqr / 1.349, 1.0))
        source = np.where(mad > 1e-10, "scaled_MAD", np.where(iqr > 0, "IQR_over_1.349", "archived_unit_fallback"))
        center = np.zeros(len(features))
        transformed = np.arcsinh(values / scale)
    elif mode == "signed_log_robust":
        logged = signed_log(values)
        low, center, high = np.percentile(logged, [25, 50, 75], axis=0)
        scale = np.where(high > low, high-low, 1.0)
        source = np.where(high > low, "log_IQR", "archived_unit_fallback")
        transformed = (logged-center)/scale
    else:
        raise ValueError("Unknown preprocessing mode")
    return Preprocessor(features, mode, center.tolist(), scale.tolist(), source.tolist(),
                        values.min(axis=0).tolist(), values.max(axis=0).tolist(),
                        raw_med.tolist(), np.median(transformed, axis=0).tolist())
