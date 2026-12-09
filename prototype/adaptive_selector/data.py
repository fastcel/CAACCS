from __future__ import annotations
from pathlib import Path
import pandas as pd

FEATURES = ["cpu_load_target_pct", "rtt_target_ms", "bandwidth_target_mbps", "packet_loss_target_pct"]
TARGET = "tls_median_success_ms"
PROFILES = ("X25519", "MLKEM768", "X25519MLKEM768")
REQUIRED = ["scenario_id", *FEATURES, "profile", TARGET]


def default_dataset_path() -> Path:
    here = Path(__file__).resolve()
    candidates = [
        here.parents[2] / "data" / "phase1c_dataset_v1" / "development_profile_summary.csv",
        here.parents[1] / "data" / "phase1c_dataset_v1" / "development_profile_summary.csv",
        Path("data/phase1c_dataset_v1/development_profile_summary.csv"),
    ]
    for path in candidates:
        if path.exists():
            return path
    return candidates[0]


def load_development_summary(path: str | Path | None = None) -> pd.DataFrame:
    path = Path(path) if path else default_dataset_path()
    if not path.exists():
        raise FileNotFoundError(
            f"Phase 1C summary not found at {path}. Place prototype/ inside the CAACCS repository "
            "so data/phase1c_dataset_v1/development_profile_summary.csv is available."
        )
    df = pd.read_csv(path)
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"Dataset is missing required columns: {missing}")
    if "dataset_split" in df.columns:
        df = df[df["dataset_split"].eq("development")].copy()
    df = df[df["profile"].isin(PROFILES)].copy()
    if df.empty:
        raise ValueError("No Phase 1C development rows found")
    return df
