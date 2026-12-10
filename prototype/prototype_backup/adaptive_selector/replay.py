from __future__ import annotations

from pathlib import Path
from typing import Iterable
import glob

import pandas as pd

from .data import repo_root, load_development_summary

PLAN_RELATIVE = Path("data") / "phase1c_experiment_plan.csv"
RAW_RELATIVE = Path("data") / "phase1c_raw"
HELD_OUT_IDS = {"C006", "C008", "C016", "C017", "C031", "C033"}

ALIASES = {
    "cpu_load_target_pct": ["cpu_load_target_pct", "cpu_target_pct", "cpu_stress_requested_pct"],
    "rtt_target_ms": ["rtt_target_ms", "rtt_ms"],
    "bandwidth_target_mbps": ["bandwidth_target_mbps", "bandwidth_mbps"],
    "packet_loss_target_pct": ["packet_loss_target_pct", "loss_pct", "packet_loss_pct"],
    "dataset_split": ["dataset_split", "split"],
}


def _first_present(columns: Iterable[str], aliases: list[str]) -> str | None:
    cols = set(columns)
    for name in aliases:
        if name in cols:
            return name
    return None


def plan_candidates() -> list[Path]:
    prototype_dir = Path(__file__).resolve().parents[1]
    cwd = Path.cwd().resolve()
    return [
        repo_root() / PLAN_RELATIVE,
        prototype_dir / PLAN_RELATIVE,
        cwd / PLAN_RELATIVE,
        cwd / "prototype" / PLAN_RELATIVE,
    ]


def raw_dir_candidates() -> list[Path]:
    prototype_dir = Path(__file__).resolve().parents[1]
    cwd = Path.cwd().resolve()
    return [
        repo_root() / RAW_RELATIVE,
        prototype_dir / RAW_RELATIVE,
        cwd / RAW_RELATIVE,
        cwd / "prototype" / RAW_RELATIVE,
    ]


def default_plan_path() -> Path | None:
    for path in plan_candidates():
        if path.exists():
            return path.resolve()
    return None


def default_raw_dir() -> Path | None:
    for path in raw_dir_candidates():
        if path.exists() and path.is_dir():
            return path.resolve()
    return None


def _normalize_catalog(df: pd.DataFrame) -> pd.DataFrame:
    if "scenario_id" not in df.columns:
        raise ValueError("Scenario plan does not contain scenario_id")

    out = pd.DataFrame({"scenario_id": df["scenario_id"].astype(str)})
    for canonical, aliases in ALIASES.items():
        src = _first_present(df.columns, aliases)
        if src is not None:
            out[canonical] = df[src]

    required = ["cpu_load_target_pct", "rtt_target_ms", "bandwidth_target_mbps", "packet_loss_target_pct"]
    missing = [c for c in required if c not in out.columns]
    if missing:
        raise ValueError(f"Scenario plan is missing fields required by the replay UI: {missing}")

    if "dataset_split" not in out.columns:
        out["dataset_split"] = out["scenario_id"].map(lambda s: "held_out" if s in HELD_OUT_IDS else "development")

    for c in required:
        out[c] = pd.to_numeric(out[c], errors="coerce")
    out["dataset_split"] = out["dataset_split"].astype(str).str.lower().str.replace("-", "_")
    out["dataset_split"] = out["dataset_split"].replace({"heldout": "held_out", "holdout": "held_out", "held_out": "held_out", "dev": "development"})
    out.loc[out["scenario_id"].isin(HELD_OUT_IDS), "dataset_split"] = "held_out"
    return out.sort_values("scenario_id").reset_index(drop=True)


def load_scenario_catalog() -> tuple[pd.DataFrame, str]:
    """Return all planned scenarios when the frozen plan is present.

    Falls back to the 30 development scenarios represented in the finalized summary.
    No held-out context is synthesized if the plan is unavailable.
    """
    plan = default_plan_path()
    if plan is not None:
        return _normalize_catalog(pd.read_csv(plan)), str(plan)

    summary = load_development_summary()
    cols = ["scenario_id", "cpu_load_target_pct", "rtt_target_ms", "bandwidth_target_mbps", "packet_loss_target_pct"]
    catalog = summary[cols].drop_duplicates("scenario_id").copy()
    catalog["dataset_split"] = "development"
    catalog = catalog.sort_values("scenario_id").reset_index(drop=True)
    return catalog, "derived from development_profile_summary.csv (frozen plan not found)"


def scenario_rows(scenario_id: str) -> pd.DataFrame:
    df = load_development_summary()
    return df[df["scenario_id"].astype(str).eq(str(scenario_id))].copy()


def _candidate_raw_files(scenario_id: str) -> list[Path]:
    raw_dir = default_raw_dir()
    if raw_dir is None:
        return []
    candidates = []
    for path in raw_dir.glob(f"*{scenario_id}*.csv"):
        name = path.name.lower()
        if "cpu_samples" in name:
            continue
        candidates.append(path)
    return sorted(candidates)


def _looks_like_full_probe_batch(df: pd.DataFrame, scenario_id: str) -> bool:
    if len(df) != 60:
        return False
    if "scenario_id" in df.columns and not df["scenario_id"].astype(str).eq(scenario_id).all():
        return False
    if "profile" not in df.columns:
        return False
    counts = df["profile"].value_counts().to_dict()
    if sorted(counts.values()) != [20, 20, 20]:
        return False
    if "measurement_method" in df.columns:
        vals = " ".join(df["measurement_method"].dropna().astype(str).str.lower().unique())
        if vals and "probe" not in vals:
            return False
    return True


def load_raw_scenario(scenario_id: str) -> tuple[pd.DataFrame | None, str | None]:
    """Load the accepted-looking 60-row raw batch if it is present in the repository.

    The replay UI remains useful from the 90-row summary even when raw batches are not
    available locally.
    """
    for path in _candidate_raw_files(scenario_id):
        try:
            df = pd.read_csv(path)
        except Exception:
            continue
        if _looks_like_full_probe_batch(df, scenario_id):
            return df, str(path)
    return None, None


def scenario_context(catalog: pd.DataFrame, scenario_id: str) -> dict:
    row = catalog[catalog["scenario_id"].astype(str).eq(str(scenario_id))]
    if row.empty:
        raise KeyError(f"Unknown scenario: {scenario_id}")
    return row.iloc[0].to_dict()
