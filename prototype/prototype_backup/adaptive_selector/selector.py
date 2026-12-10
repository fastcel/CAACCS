from __future__ import annotations

from dataclasses import dataclass

from .data import PROFILES

DISPLAY = {
    "X25519": "X25519",
    "MLKEM768": "ML-KEM-768",
    "X25519MLKEM768": "X25519 + ML-KEM-768",
}

SECURITY_ALLOWED = {
    "Classical acceptable": set(PROFILES),
    "Post-quantum required": {"MLKEM768", "X25519MLKEM768"},
    "Hybrid required": {"X25519MLKEM768"},
}

PEER_ALLOWED = {
    "All profiles": set(PROFILES),
    "PQ capable": {"MLKEM768", "X25519MLKEM768"},
    "Hybrid capable": {"X25519", "X25519MLKEM768"},
    "Classical only": {"X25519"},
}


@dataclass(frozen=True)
class Recommendation:
    selected: str
    eligible: tuple[str, ...]
    predictions_ms: dict[str, float]


def recommend(predictions_ms: dict[str, float], security: str, peer: str) -> Recommendation:
    allowed_security = SECURITY_ALLOWED.get(security)
    allowed_peer = PEER_ALLOWED.get(peer)
    if allowed_security is None or allowed_peer is None:
        raise ValueError("Unknown security or peer-support option")

    eligible = tuple(p for p in PROFILES if p in allowed_security and p in allowed_peer)
    if not eligible:
        raise ValueError("No cryptographic configuration satisfies both the selected security requirement and peer support.")

    selected = min(eligible, key=lambda p: (predictions_ms[p], p))
    return Recommendation(selected=selected, eligible=eligible, predictions_ms=predictions_ms)
