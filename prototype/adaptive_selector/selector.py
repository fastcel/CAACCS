from __future__ import annotations
from dataclasses import dataclass

PROFILES = ("X25519", "MLKEM768", "X25519MLKEM768")
DISPLAY = {"X25519": "X25519", "MLKEM768": "ML-KEM-768", "X25519MLKEM768": "X25519 + ML-KEM-768"}

@dataclass(frozen=True)
class Recommendation:
    selected: str
    eligible: tuple[str, ...]
    excluded: dict[str, str]
    predictions_ms: dict[str, float]


def eligible_profiles(security: str, peer_support: str = "All profiles") -> tuple[str, ...]:
    if security == "Classical acceptable":
        allowed = list(PROFILES)
    elif security == "Post-quantum required":
        allowed = ["MLKEM768", "X25519MLKEM768"]
    elif security == "Hybrid required":
        allowed = ["X25519MLKEM768"]
    else:
        raise ValueError("Unknown security requirement")

    if peer_support == "Classical only":
        supported = {"X25519"}
    elif peer_support == "PQ capable":
        supported = set(PROFILES)
    elif peer_support == "Hybrid capable":
        supported = {"X25519", "X25519MLKEM768"}
    else:
        supported = set(PROFILES)
    return tuple(p for p in allowed if p in supported)


def recommend(predictions_ms: dict[str, float], security: str, peer_support: str = "All profiles") -> Recommendation:
    eligible = eligible_profiles(security, peer_support)
    if not eligible:
        raise ValueError("No cryptographic profile satisfies both the security requirement and peer compatibility.")
    excluded = {p: "Excluded by security/compatibility constraint" for p in PROFILES if p not in eligible}
    selected = min(eligible, key=lambda p: (predictions_ms[p], p))
    return Recommendation(selected, eligible, excluded, predictions_ms)
