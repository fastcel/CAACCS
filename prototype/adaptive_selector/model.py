from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import json
import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

from .data import FEATURES, PROFILES, TARGET, load_development_summary

MODEL_FEATURES = [*FEATURES, "profile"]


def make_pipeline(random_state: int = 42) -> Pipeline:
    prep = ColumnTransformer([
        ("profile", OneHotEncoder(handle_unknown="ignore"), ["profile"]),
    ], remainder="passthrough")
    model = RandomForestRegressor(
        n_estimators=400, min_samples_leaf=1, random_state=random_state, n_jobs=-1
    )
    return Pipeline([("preprocess", prep), ("model", model)])


def evaluate_grouped(df: pd.DataFrame, splits: int = 5) -> dict:
    n_groups = df["scenario_id"].nunique()
    splits = min(splits, n_groups)
    cv = GroupKFold(n_splits=splits)
    pred = cross_val_predict(
        make_pipeline(), df[MODEL_FEATURES], df[TARGET],
        groups=df["scenario_id"], cv=cv, n_jobs=None,
    )
    scored = df[["scenario_id", "profile", TARGET]].copy()
    scored["prediction_ms"] = pred
    mae = mean_absolute_error(scored[TARGET], pred)
    rmse = mean_squared_error(scored[TARGET], pred) ** 0.5

    correct = 0
    regrets = []
    for _, group in scored.groupby("scenario_id"):
        predicted_choice = group.loc[group["prediction_ms"].idxmin()]
        oracle = group.loc[group[TARGET].idxmin()]
        correct += int(predicted_choice["profile"] == oracle["profile"])
        regrets.append(float(predicted_choice[TARGET] - oracle[TARGET]))
    return {
        "grouped_cv_folds": splits,
        "independent_scenarios": int(n_groups),
        "scenario_profile_rows": int(len(df)),
        "mae_ms": round(float(mae), 3),
        "rmse_ms": round(float(rmse), 3),
        "selection_accuracy": round(correct / n_groups, 4),
        "mean_selection_regret_ms": round(float(np.mean(regrets)), 3),
    }


def train_and_save(dataset_path=None, model_path=None, metrics_path=None):
    df = load_development_summary(dataset_path)
    metrics = evaluate_grouped(df)
    pipeline = make_pipeline()
    pipeline.fit(df[MODEL_FEATURES], df[TARGET])
    model_path = Path(model_path or Path(__file__).parents[1] / "models" / "selector_model.joblib")
    metrics_path = Path(metrics_path or model_path.with_name("metrics.json"))
    model_path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, model_path)
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return pipeline, metrics


def load_model(model_path=None):
    path = Path(model_path or Path(__file__).parents[1] / "models" / "selector_model.joblib")
    if not path.exists():
        model, _ = train_and_save(model_path=path)
        return model
    return joblib.load(path)


def predict_profiles(model, cpu: float, rtt: float, bandwidth: float, loss: float) -> dict[str, float]:
    rows = pd.DataFrame([
        {"cpu_load_target_pct": cpu, "rtt_target_ms": rtt, "bandwidth_target_mbps": bandwidth,
         "packet_loss_target_pct": loss, "profile": profile}
        for profile in PROFILES
    ])
    values = model.predict(rows[MODEL_FEATURES])
    return {profile: round(float(value), 3) for profile, value in zip(PROFILES, values)}
