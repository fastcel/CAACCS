from __future__ import annotations

from pathlib import Path
import pandas as pd

FEATURES = [
    "cpu_load_target_pct",
    "rtt_target_ms",
    "bandwidth_target_mbps",
    "packet_loss_target_pct",
]
TARGET = "tls_median_success_ms"
PROFILES = ("X25519", "MLKEM768", "X25519MLKEM768")
REQUIRED = ["scenario_id", *FEATURES, "profile", TARGET]
DATASET_RELATIVE = Path("data") / "phase1c_dataset_v1" / "development_profile_summary.csv"


def repo_root() -> Path:
    return Path(__file__).resolve().parents[2]


def dataset_candidates() -> list[Path]:
    prototype_dir = Path(__file__).resolve().parents[1]
    cwd = Path.cwd().resolve()
    candidates = [
        repo_root() / DATASET_RELATIVE,
        prototype_dir / DATASET_RELATIVE,
        cwd / DATASET_RELATIVE,
        cwd / "prototype" / DATASET_RELATIVE,
    ]
    seen: set[Path] = set()
    out: list[Path] = []
    for p in candidates:
        p = p.resolve()
        if p not in seen:
            seen.add(p)
            out.append(p)
    return out


def default_dataset_path() -> Path:
    for p in dataset_candidates():
        if p.exists():
            return p
    return dataset_candidates()[0]


def load_development_summary(path: str | Path | None = None) -> pd.DataFrame:
    path = Path(path).resolve() if path else default_dataset_path()
    if not path.exists():
        checked = "\n  - ".join(str(p) for p in dataset_candidates())
        raise FileNotFoundError(
            "Phase 1C development profile summary was not found. Checked:\n  - " + checked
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
