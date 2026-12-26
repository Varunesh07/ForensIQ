"""Local, checksum-verified persistence of model and preprocessing together.

Joblib is a pickle-based format. A digest detects corruption, not malicious
replacement. Loading requires explicit trust and an independently known digest.
"""
from dataclasses import asdict
from pathlib import Path
import hashlib
import importlib.metadata as metadata
import json
import platform

import joblib
import pandas as pd

from .isolation_forest import IsolationModel, IF_FEATURES, IF_SEED
from .cash_regression import CashModel, CASH_FEATURES, CASH_TARGET

MODEL_VERSION = "phase_1c2_frozen_reference_v1"
DEPENDENCIES = ("numpy", "pandas", "scipy", "scikit-learn", "joblib", "threadpoolctl")


def sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def fingerprint(frame):
    """Hash the ordered exact training rows, including identity and predictors."""
    return hashlib.sha256(frame.to_csv(index=True,lineterminator="\n",float_format="%.17g").encode("utf-8")).hexdigest()


def versions():
    return {"python": platform.python_version(), **{p:metadata.version(p) for p in DEPENDENCIES}}


def save_model(model, directory, name, training, dataset_version, reference_id, source_fingerprints=None):
    directory = Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    if isinstance(model,IsolationModel) and name=="IF_signed":
        features, target, seed = IF_FEATURES,None,IF_SEED
    elif isinstance(model,CashModel) and name=="RidgePlus_cash":
        features, target, seed = CASH_FEATURES,CASH_TARGET,None
    else:
        raise ValueError("Unapproved model type or identifier")
    if model.preprocessing.features != features:
        raise ValueError("Model preprocessing schema does not match its identifier")
    if not training.index.is_unique or training.index.name != "id":
        raise ValueError("Training membership requires unique observation IDs")
    fields=["symbol","basis","fy_end_year",*features]+([target] if target else [])
    if not training.basis.eq("standalone").all() or not training.fy_end_year.between(2018,2022).all():
        raise ValueError("Model persistence requires the approved chronological training period")
    artifact=directory/(name+".joblib")
    joblib.dump(model,artifact,compress=3)
    info=dict(model_id=name,model_version=MODEL_VERSION,dataset_version=dataset_version,
              reference_id=reference_id,feature_order=list(features),target=target,
              training_observations=len(training),training_companies=int(training.symbol.nunique()),
              training_first_fy=int(training.fy_end_year.min()),training_last_fy=int(training.fy_end_year.max()),
              training_membership_sha256=hashlib.sha256("\n".join(map(str,training.index)).encode()).hexdigest(),
              training_input_sha256=fingerprint(training[fields]),
              source_input_fingerprints=source_fingerprints or {},
              preprocessing=asdict(model.preprocessing),hyperparameters=model.estimator.get_params(),
              random_seed=seed,dependencies=versions(),artifact=artifact.name,artifact_sha256=sha256(artifact),
              limitations="Frozen retrospective application reference; no filing-date forecasting or calibrated risk.")
    if isinstance(model,CashModel):
        info.update(coefficients=dict(zip(features,model.estimator.coef_.tolist())),
                    intercept=float(model.estimator.intercept_),training_median_cash=model.training_median)
    else:
        info["effective_max_samples"]=int(model.estimator.max_samples_)
    (directory/(name+".json")).write_text(json.dumps(info,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    return artifact,info


def load_trusted_model(artifact, info, expected_sha256, *, trusted=False):
    """Load a locally produced artifact only with explicit trust and known checksum."""
    artifact=Path(artifact)
    if not trusted:
        raise ValueError("Untrusted Joblib artifacts must never be loaded")
    if artifact.name!=info["artifact"] or info["artifact_sha256"]!=expected_sha256 or sha256(artifact)!=expected_sha256:
        raise ValueError("Model artifact checksum or identity mismatch")
    if info["model_version"]!=MODEL_VERSION or info["dependencies"]!=versions():
        raise ValueError("Model version or dependency environment differs; regenerate locally")
    name=info["model_id"]
    expected={"IF_signed":(IsolationModel,IF_FEATURES),"RidgePlus_cash":(CashModel,CASH_FEATURES)}
    if name not in expected or tuple(info["feature_order"])!=expected[name][1]:
        raise ValueError("Incompatible model feature schema")
    model=joblib.load(artifact)
    if not isinstance(model,expected[name][0]) or model.preprocessing.features!=expected[name][1]:
        raise ValueError("Persisted model type or feature ordering differs")
    if model.estimator.n_features_in_!=len(expected[name][1]):
        raise ValueError("Persisted estimator input dimension differs")
    # JSON normalizes tuples to lists. Compare normalized metadata and parameters.
    if json.loads(json.dumps(asdict(model.preprocessing)))!=json.loads(json.dumps(info["preprocessing"])):
        raise ValueError("Persisted preprocessing differs from its metadata")
    if model.estimator.get_params()!=info["hyperparameters"]:
        raise ValueError("Persisted estimator parameters differ")
    if name=="RidgePlus_cash":
        if (info["target"]!=CASH_TARGET or info["training_median_cash"]!=model.training_median
                or info["coefficients"]!=dict(zip(CASH_FEATURES,model.estimator.coef_.tolist()))
                or info["intercept"]!=float(model.estimator.intercept_)):
            raise ValueError("Persisted cash model target or coefficient metadata differs")
    elif info["effective_max_samples"]!=int(model.estimator.max_samples_) or info["random_seed"]!=IF_SEED:
        raise ValueError("Persisted Isolation Forest sampling metadata differs")
    return model
