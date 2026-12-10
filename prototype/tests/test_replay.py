import pandas as pd
from adaptive_selector.replay import _looks_like_full_probe_batch


def test_full_probe_batch_shape():
    rows = []
    for profile in ["X25519", "MLKEM768", "X25519MLKEM768"]:
        for i in range(20):
            rows.append({"scenario_id": "C001", "profile": profile, "measurement_method": "probe"})
    assert _looks_like_full_probe_batch(pd.DataFrame(rows), "C001")
