from __future__ import annotations

from pathlib import Path
import hashlib
import json

import joblib
import numpy as np
import pandas as pd
from sklearn import __version__ as sklearn_version
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from .data import FEATURES, PROFILES, TARGET, default_dataset_path, load_development_summary

MODEL_FEATURES = [*FEATURES, "profile"]


def make_pipeline(random_state: int = 42) -> Pipeline:
    prep = ColumnTransformer(
        [("profile", OneHotEncoder(handle_unknown="ignore"), ["profile"])],
        remainder="passthrough",
    )
    model = RandomForestRegressor(
        n_estimators=400,
        min_samples_leaf=1,
        random_state=random_state,
        n_jobs=-1,
    )
    return Pipeline([("preprocess", prep), ("model", model)])


def evaluate_grouped(df: pd.DataFrame, splits: int = 5) -> dict:
    n_groups = int(df["scenario_id"].nunique())
    if n_groups < 2:
        raise ValueError("At least two independent scenarios are required for grouped evaluation")
    splits = min(splits, n_groups)
    cv = GroupKFold(n_splits=splits)
    pred = cross_val_predict(
        make_pipeline(),
        df[MODEL_FEATURES],
        df[TARGET],
        groups=df["scenario_id"],
        cv=cv,
        n_jobs=None,
    )

    scored = df[["scenario_id", "profile", TARGET]].copy()
    scored["prediction_ms"] = pred
    mae = mean_absolute_error(scored[TARGET], pred)
    rmse = mean_squared_error(scored[TARGET], pred) ** 0.5

    correct = 0
    regrets: list[float] = []
    for _, group in scored.groupby("scenario_id"):
        predicted_choice = group.loc[group["prediction_ms"].idxmin()]
        oracle = group.loc[group[TARGET].idxmin()]
        correct += int(predicted_choice["profile"] == oracle["profile"])
        regrets.append(float(predicted_choice[TARGET] - oracle[TARGET]))

    return {
        "grouped_cv_folds": splits,
        "independent_scenarios": n_groups,
        "scenario_profile_rows": int(len(df)),
        "mae_ms": round(float(mae), 3),
        "rmse_ms": round(float(rmse), 3),
        "selection_accuracy": round(correct / n_groups, 4),
        "mean_selection_regret_ms": round(float(np.mean(regrets)), 3),
    }


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def train_and_save(dataset_path=None, model_path=None, metrics_path=None):
    dataset_path = Path(dataset_path).resolve() if dataset_path else default_dataset_path()
    df = load_development_summary(dataset_path)
    metrics = evaluate_grouped(df)

    pipeline = make_pipeline()
    pipeline.fit(df[MODEL_FEATURES], df[TARGET])

    model_path = Path(model_path or Path(__file__).parents[1] / "models" / "selector_model.joblib")
    metrics_path = Path(metrics_path or model_path.with_name("metrics.json"))
    model_path.parent.mkdir(parents=True, exist_ok=True)

    metrics.update(
        {
            "model": "RandomForestRegressor",
            "target": TARGET,
            "dataset_sha256": _sha256(dataset_path),
            "sklearn_version": sklearn_version,
        }
    )
    joblib.dump(pipeline, model_path)
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return pipeline, metrics


def load_model(model_path=None):
    path = Path(model_path or Path(__file__).parents[1] / "models" / "selector_model.joblib")
    metrics_path = path.with_name("metrics.json")
    dataset_path = default_dataset_path()

    if path.exists() and metrics_path.exists() and dataset_path.exists():
        try:
            metadata = json.loads(metrics_path.read_text(encoding="utf-8"))
            compatible = (
                metadata.get("dataset_sha256") == _sha256(dataset_path)
                and metadata.get("sklearn_version") == sklearn_version
            )
            if compatible:
                return joblib.load(path)
        except Exception:
            pass

    model, _ = train_and_save(dataset_path=dataset_path, model_path=path, metrics_path=metrics_path)
    return model


def predict_profiles(model, cpu: float, rtt: float, bandwidth: float, loss: float) -> dict[str, float]:
    rows = pd.DataFrame(
        [
            {
                "cpu_load_target_pct": cpu,
                "rtt_target_ms": rtt,
                "bandwidth_target_mbps": bandwidth,
                "packet_loss_target_pct": loss,
                "profile": profile,
            }
            for profile in PROFILES
        ]
    )
    values = model.predict(rows[MODEL_FEATURES])
    return {profile: round(float(value), 3) for profile, value in zip(PROFILES, values)}
