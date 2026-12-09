# CAACCS Adaptive Selector Prototype v0.1

ML-backed presentation prototype for the CAACCS FYP. It uses the **Phase 1C development profile summary** to predict median TLS handshake latency for X25519, ML-KEM-768, and X25519+ML-KEM-768 under a supplied runtime context.

## Design

The application deliberately separates two decisions:

1. **Mandatory policy filter** — security and peer compatibility determine which profiles are allowed. This is not a performance score.
2. **ML performance ranking** — a `RandomForestRegressor` predicts `tls_median_success_ms` for every candidate profile. The eligible profile with the lowest predicted latency is recommended.

This replaces the older weighted/rule-based performance selector.

## Repository placement

Copy this entire `prototype/` directory into the root of `fastcel/CAACCS`:

```text
CAACCS/
├── data/
│   └── phase1c_dataset_v1/
│       └── development_profile_summary.csv
├── prototype/
│   ├── app.py
│   ├── train_model.py
│   ├── evaluate_model.py
│   ├── adaptive_selector/
│   └── models/
└── ...
```

## Run

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\\Scripts\\activate
pip install -r prototype/requirements.txt
python prototype/train_model.py
streamlit run prototype/app.py
```

If `models/selector_model.joblib` is absent, the Streamlit application will train it automatically from the development summary.

## Evaluation

```bash
python prototype/evaluate_model.py
pytest prototype/tests -q
```

Evaluation uses `GroupKFold` with `scenario_id` as the group. This is essential: the three profile rows belonging to one controlled runtime context remain together in a fold. The repeated Phase 1C trials must not be treated as independent contexts.

Reported metrics include MAE, RMSE, profile-selection accuracy, and mean selection regret relative to the fastest measured profile in each validation context.

## Scope / claims

- Development-data prototype, not a production TLS controller.
- Uses controlled Phase 1C features: CPU-load target, RTT target, configured bandwidth, and configured packet loss.
- Does not train on observed CPU/RTT diagnostics as independent interventions.
- Does not use the six sealed held-out scenarios.
- All Phase 1C development attempts succeeded, so this version does **not** train a success/failure model.
- TLS handshake time is end-to-end handshake timing and includes network/protocol/scheduling effects; it is not pure KEM execution time.
- Inputs are restricted to the controlled Phase 1C grid for the presentation UI to avoid implying unsupported generalization.

## Presentation flow

The Streamlit interface follows the supplied dark purple Figma concept:

1. Get a Recommendation — runtime context + policy.
2. Recommended Configuration — selected profile and predicted latency.
3. Compare — all three ML predictions and eligibility status.
4. Available Configurations — short profile descriptions.

## Next steps

After the presentation, sensible extensions are nested/grouped model comparison, uncertainty estimates, sealed held-out evaluation after the protocol is frozen, additional devices/context dimensions, and integration with a real TLS configuration/negotiation layer.
