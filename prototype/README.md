# CAACCS Adaptive Selector Prototype v0.5

Presentation prototype for the CAACCS FYP. v0.5 connects the two halves of the project in one Streamlit application:

1. **ML Recommendation** — predicts median TLS handshake latency for the three Phase 1C key-establishment profiles and recommends the lowest-latency policy-eligible option.
2. **Phase 1C Dataset Replay** — browses the frozen benchmark scenario plan and replays stored development results without rerunning privileged Linux experiments.

## Repository placement

Copy this entire `prototype/` directory into the root of `fastcel/CAACCS`:

```text
CAACCS/
├── data/
│   ├── phase1c_experiment_plan.csv
│   ├── phase1c_raw/
│   └── phase1c_dataset_v1/
│       └── development_profile_summary.csv
├── prototype/
│   ├── app.py
│   ├── train_model.py
│   ├── evaluate_model.py
│   ├── adaptive_selector/
│   │   ├── data.py
│   │   ├── model.py
│   │   ├── replay.py
│   │   └── selector.py
│   └── models/
└── ...
```

The replay tab uses the **canonical repository data**. It does not contain copied or synthetic benchmark results.

## Run

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r prototype/requirements.txt
python prototype/train_model.py
streamlit run prototype/app.py
```

If a compatible trained model is absent, the recommendation tab can retrain it automatically from the development summary.

## v0.5 — Phase 1C Dataset Replay

The new tab is intentionally a **stored-result replay**, not a fake live benchmark.

It provides:

- Scenario presets from `data/phase1c_experiment_plan.csv` when available.
- Filters for CPU target, RTT, bandwidth, packet loss and split.
- All planned scenario IDs, including the six held-out IDs.
- Held-out scenarios are clearly marked **reserved** and never display fabricated results.
- A client → TLS server animation when a collected development scenario is replayed.
- Stored context/result cards from `development_profile_summary.csv`.
- Median, p95, maximum and success-count comparison for X25519, ML-KEM-768 and X25519MLKEM768.
- A measured-median comparison chart.
- A preview of the original 60-trial raw batch when `data/phase1c_raw/` is present in the checkout.
- A short explanation of the original Phase 1C generation path and how the resulting 90 summary rows feed the ML model.

The app never invokes `stress-ng`, `tc netem`, OpenSSL server processes, or the C probe from the replay tab.

## ML design

The recommendation tab deliberately separates two decisions:

1. **Mandatory policy filter** — security and peer compatibility determine which profiles are allowed.
2. **ML performance ranking** — a `RandomForestRegressor` predicts `tls_median_success_ms` for every profile, and the lowest predicted eligible profile is highlighted.

Current training configuration:

- Features: CPU-load target, RTT target, configured bandwidth, configured packet loss, profile.
- Target: `tls_median_success_ms`.
- Model: `RandomForestRegressor`, 400 trees, `random_state=42`.
- Evaluation: 5-fold `GroupKFold` using `scenario_id` as the group.

Grouping is essential because the three profile rows associated with one operating context must stay in the same fold.

## Scope / claims

- Development-data prototype, not a production TLS controller.
- The six sealed held-out scenarios are not used for training or replay results.
- The 1,800 Phase 1C measurements are real repeated TLS connections; the ML model is trained on the 90 scenario/profile summaries representing 30 development contexts.
- TLS handshake timing is end-to-end `SSL_connect()` timing and includes network/protocol/scheduling effects; it is not isolated KEM execution time.
- Dataset replay is a presentation/inspection layer over already collected measurements, not a claim that the benchmark is being rerun in the browser.

## Evaluation

```bash
python prototype/evaluate_model.py
pytest prototype/tests -q
```

Reported ML metrics include MAE, RMSE, exact profile-selection accuracy and mean selection regret.
