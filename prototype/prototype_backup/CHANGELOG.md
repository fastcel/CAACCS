# Changelog

## v0.5 — Dataset Replay

- Added a second Streamlit tab: **Phase 1C Dataset Replay**.
- Loads the frozen scenario plan from the CAACCS repository when present.
- Adds preset scenario buttons and CPU/RTT/bandwidth/loss/split filters.
- Clearly marks the six held-out scenarios as reserved and never fabricates results for them.
- Adds a client → TLS server packet animation for stored development-scenario replay.
- Fetches per-profile results from the finalized 90-row development summary.
- Shows median, p95, maximum, attempts and successes for each profile.
- Adds a measured-median comparison chart.
- Detects and previews the original 60-trial raw batch when `data/phase1c_raw/` is available.
- Adds an on-screen explanation of the original benchmark generation path and its connection to ML training.
- Preserves the v0.4 recommendation behavior, grouped Random Forest training and near-tie messaging.
