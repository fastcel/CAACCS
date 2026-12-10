from adaptive_selector.selector import recommend


def test_pq_policy_excludes_classical_even_when_faster():
    preds = {"X25519": 10.0, "MLKEM768": 12.0, "X25519MLKEM768": 13.0}
    rec = recommend(preds, "Post-quantum required", "All profiles")
    assert rec.selected == "MLKEM768"
    assert "X25519" not in rec.eligible


def test_classical_acceptable_allows_fastest():
    preds = {"X25519": 10.0, "MLKEM768": 12.0, "X25519MLKEM768": 13.0}
    rec = recommend(preds, "Classical acceptable", "All profiles")
    assert rec.selected == "X25519"
