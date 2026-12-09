from adaptive_selector.selector import eligible_profiles, recommend

def test_pq_policy_filters_classical():
    assert eligible_profiles("Post-quantum required") == ("MLKEM768", "X25519MLKEM768")

def test_ml_prediction_determines_winner_after_filter():
    preds = {"X25519": 10.0, "MLKEM768": 20.0, "X25519MLKEM768": 19.0}
    rec = recommend(preds, "Post-quantum required")
    assert rec.selected == "X25519MLKEM768"
    assert "X25519" in rec.excluded
