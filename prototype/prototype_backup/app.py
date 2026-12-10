from __future__ import annotations

import json
import time
from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from adaptive_selector.data import PROFILES
from adaptive_selector.model import load_model, predict_profiles
from adaptive_selector.replay import (
    load_raw_scenario,
    load_scenario_catalog,
    scenario_context,
    scenario_rows,
)
from adaptive_selector.selector import DISPLAY, recommend

st.set_page_config(
    page_title="CAACCS Adaptive Cryptography",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
<style>
.stApp { background: radial-gradient(circle at 70% 5%, #21104c 0, #09051b 42%, #05030f 100%); color:#f7f4ff; }
.block-container { max-width:1180px; padding-top:1.4rem; padding-bottom:3rem; }
[data-testid="stHeader"] { background: transparent; }
h1,h2,h3,p,label { color:#f7f4ff !important; }
.caaccs-nav {display:flex;justify-content:space-between;align-items:center;padding:.7rem 0 1.5rem;border-bottom:1px solid #35295b;margin-bottom:1.1rem}
.brand {font-weight:800;font-size:1.05rem}.brand span {color:#b9a3ff}
.pill {display:inline-block;padding:.28rem .62rem;border:1px solid #6d55bd;border-radius:999px;color:#cbbcff;font-size:.78rem;margin-right:.35rem}
.hero {background:linear-gradient(135deg,#28125d,#20104b);border:1px solid #5a43a4;border-radius:16px;padding:1.5rem 1.7rem;box-shadow:0 14px 40px #0006;margin-bottom:1rem}
.hero .eyebrow {color:#bda9ff;font-size:.8rem;text-transform:uppercase;letter-spacing:.12em}.hero h2 {margin:.25rem 0 .4rem;font-size:2rem}.muted {color:#b9afd0!important}
.metric-card {background:#100824;border:1px solid #382968;border-radius:14px;padding:1rem;height:100%}.metric-card strong{font-size:1.35rem}.winner{border-color:#8c6cff;box-shadow:0 0 0 1px #8c6cff55 inset}
.eval-card {background:linear-gradient(145deg,#12092b,#0d071f);border:1px solid #3f2e70;border-radius:14px;padding:1rem 1.05rem;min-height:118px}.eval-card .value{font-size:1.65rem;font-weight:800;margin:.15rem 0}.eval-card .label{font-size:.78rem;color:#b9afd0;text-transform:uppercase;letter-spacing:.08em}.eval-card .hint{font-size:.78rem;color:#9488aa;margin-top:.2rem}
.notice {background:#120a29;border-left:3px solid #8c6cff;padding:.8rem 1rem;border-radius:8px;color:#cfc5e6;margin:.7rem 0 1.2rem}
.replay-context {background:linear-gradient(135deg,#150b31,#100824);border:1px solid #443078;border-radius:16px;padding:1.15rem 1.3rem;margin:.55rem 0 1rem}
.replay-context .sid {font-size:1.55rem;font-weight:800}.replay-context .sub {color:#b9afd0;font-size:.9rem}
.status-ok {display:inline-block;padding:.24rem .58rem;border-radius:999px;border:1px solid #55bba9;color:#8be5d0;font-size:.75rem}
.status-held {display:inline-block;padding:.24rem .58rem;border-radius:999px;border:1px solid #9b78e9;color:#cab8ff;font-size:.75rem}
.stButton>button {background:linear-gradient(90deg,#6d48d8,#8c65ef);color:white;border:0;border-radius:10px;font-weight:700;min-height:42px}
.stButton>button:hover {border:0;color:white;filter:brightness(1.08)}
div[data-baseweb="select"]>div, .stNumberInput input {background:#100824!important;border-color:#3c2d68!important;color:white!important}
[data-testid="stDataFrame"] {border:1px solid #382968;border-radius:12px;overflow:hidden}
[data-baseweb="tab-list"] {gap:.45rem}
[data-baseweb="tab"] {background:#100824;border:1px solid #382968;border-radius:10px;padding:.55rem 1rem}
[aria-selected="true"][data-baseweb="tab"] {border-color:#8c6cff;background:#21104c}
</style>
""",
    unsafe_allow_html=True,
)

st.markdown(
    '<div class="caaccs-nav"><div class="brand">✦ <span>CAACCS</span> Adaptive Cryptography</div>'
    '<div><span class="pill">Random Forest regression</span><span class="pill">Phase 1C</span><span class="pill">Prototype v0.5</span></div></div>',
    unsafe_allow_html=True,
)


@st.cache_resource
def get_model():
    return load_model()


try:
    model = get_model()
    model_error = None
except Exception as exc:
    model = None
    model_error = str(exc)

metrics_path = Path(__file__).parent / "models" / "metrics.json"
metrics = json.loads(metrics_path.read_text(encoding="utf-8")) if metrics_path.exists() else None
typical_mae_ms = float(metrics["mae_ms"]) if metrics and "mae_ms" in metrics else None

if "result" not in st.session_state:
    st.session_state.result = None
if "replay_selected" not in st.session_state:
    st.session_state.replay_selected = None
if "replay_ready" not in st.session_state:
    st.session_state.replay_ready = None

peer_labels = {
    "All profiles": "All three profiles supported",
    "PQ capable": "Post-quantum capable peer",
    "Hybrid capable": "Hybrid-capable peer",
    "Classical only": "Classical-only peer",
}


def packet_animation_html(scenario_id: str) -> str:
    return f"""
    <div class="replay-root">
      <style>
        .replay-root {{font-family:Inter,system-ui,sans-serif;color:#f7f4ff;background:#0b061c;border:1px solid #49347f;border-radius:16px;padding:18px 24px;}}
        .lane {{display:grid;grid-template-columns:170px 1fr 170px;align-items:center;gap:18px;}}
        .node {{background:#140b2e;border:1px solid #5b43a4;border-radius:14px;padding:14px;text-align:center;}}
        .icon {{font-size:32px;margin-bottom:4px}} .label {{font-weight:800}} .sub {{font-size:12px;color:#b9afd0;margin-top:3px}}
        .wire {{position:relative;height:8px;border-radius:999px;background:#2c2440;overflow:visible;}}
        .packet {{position:absolute;top:-8px;left:0;width:24px;height:24px;border-radius:7px;background:linear-gradient(135deg,#8c65ef,#d1c3ff);box-shadow:0 0 18px #8c65ef;animation:send 1.15s ease-in-out 1;}}
        .packet:after {{content:'TLS';position:absolute;font-size:7px;font-weight:800;color:#160b31;left:4px;top:7px;}}
        .pulse {{position:absolute;inset:-6px;border:1px solid #8c65ef;border-radius:999px;opacity:.3;animation:pulse 1.15s ease-out 1;}}
        .caption {{text-align:center;margin-top:12px;color:#cfc5e6;font-size:12px;letter-spacing:.02em}}
        @keyframes send {{0%{{left:0;transform:scale(.9)}}45%{{transform:scale(1.1)}}100%{{left:calc(100% - 24px);transform:scale(.95)}}}}
        @keyframes pulse {{0%{{opacity:.1}}50%{{opacity:.55}}100%{{opacity:.1}}}}
        @media (prefers-reduced-motion: reduce) {{.packet,.pulse{{animation:none}}.packet{{left:calc(100% - 24px)}}}}
      </style>
      <div class="lane">
        <div class="node"><div class="icon">💻</div><div class="label">Benchmark Client</div><div class="sub">LAPTOP01 · OpenSSL probe</div></div>
        <div class="wire"><div class="pulse"></div><div class="packet"></div></div>
        <div class="node"><div class="icon">🖥️</div><div class="label">TLS Test Server</div><div class="sub">fyp-server · TLS 1.3</div></div>
      </div>
      <div class="caption">Replaying stored Phase 1C result for <b>{scenario_id}</b> — no live benchmark is executed.</div>
    </div>
    """


def render_recommendation_tab():
    st.title("Get a Recommendation")
    st.caption(
        "Describe the runtime context. A trained Random Forest regression model predicts median TLS handshake "
        "latency for each candidate profile; mandatory security and peer-support constraints determine which "
        "profiles are eligible."
    )

    if model is None:
        st.error(f"Model could not be loaded/trained: {model_error}")
        st.info("Place `prototype/` inside the CAACCS repository and run `python prototype/train_model.py`.")
        return

    st.markdown("### System Context")
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        cpu = st.select_slider("CPU load target", options=[20, 50, 80], value=50, format_func=lambda x: f"{x}%")
    with c2:
        rtt = st.select_slider("Network latency (RTT)", options=[10, 50, 150], value=50, format_func=lambda x: f"{x} ms")
    with c3:
        bw = st.select_slider("Bandwidth", options=[5, 100], value=100, format_func=lambda x: f"{x} Mbps")
    with c4:
        loss = st.select_slider("Packet loss", options=[0.0, 2.0], value=0.0, format_func=lambda x: f"{x:g}%")

    st.markdown("### Security & Compatibility")
    a, b = st.columns(2)
    with a:
        security = st.selectbox(
            "Security requirement",
            ["Classical acceptable", "Post-quantum required", "Hybrid required"],
            index=1,
        )
    with b:
        peer = st.selectbox(
            "Peer-supported configurations",
            ["All profiles", "PQ capable", "Hybrid capable", "Classical only"],
            index=0,
            format_func=lambda value: peer_labels[value],
        )

    current_signature = (cpu, rtt, bw, float(loss), security, peer)
    if st.session_state.result is not None:
        stored_signature = (
            st.session_state.result["cpu"],
            st.session_state.result["rtt"],
            st.session_state.result["bw"],
            float(st.session_state.result["loss"]),
            st.session_state.result["security"],
            st.session_state.result["peer"],
        )
        if current_signature != stored_signature:
            st.session_state.result = None
            st.info("Inputs changed. Click **Get ML Recommendation** to generate a recommendation for the new context.")

    submitted = st.button("Get ML Recommendation", use_container_width=True, key="recommend_button")

    if submitted:
        preds = predict_profiles(model, cpu, rtt, bw, loss)
        try:
            rec = recommend(preds, security, peer)
            st.session_state.result = {
                "cpu": cpu, "rtt": rtt, "bw": bw, "loss": loss,
                "security": security, "peer": peer, "preds": preds, "rec": rec,
            }
        except ValueError as exc:
            st.error(str(exc))
            st.session_state.result = None

    result = st.session_state.result
    if result:
        rec = result["rec"]
        st.markdown("---")
        st.markdown(
            '<div class="hero"><div class="eyebrow">ML recommended configuration · Random Forest regression</div>'
            f'<h2>{DISPLAY[rec.selected]}</h2>'
            f'<p class="muted">Predicted median TLS handshake: <b>{rec.predictions_ms[rec.selected]:.2f} ms</b></p></div>',
            unsafe_allow_html=True,
        )
        st.caption(
            f"Recommendation generated for: CPU {result['cpu']}% · RTT {result['rtt']} ms · "
            f"Bandwidth {result['bw']} Mbps · Packet loss {result['loss']:g}% · "
            f"Security: {result['security']} · Peer support: {peer_labels[result['peer']]}"
        )

        eligible_count = len(rec.eligible)
        eligible_word = "profile" if eligible_count == 1 else "profiles"
        eligible_verb = "was" if eligible_count == 1 else "were"
        st.markdown(
            f'<div class="notice">The trained ML model ranks predicted performance. Security and peer support are '
            f'mandatory eligibility filters, not weighted scores. <b>{eligible_count}</b> {eligible_word} {eligible_verb} eligible '
            f'for this request.</div>',
            unsafe_allow_html=True,
        )

        near_ties = []
        if typical_mae_ms is not None:
            selected_ms = rec.predictions_ms[rec.selected]
            near_ties = [
                p for p in rec.eligible
                if p != rec.selected and (rec.predictions_ms[p] - selected_ms) <= typical_mae_ms
            ]
            if near_ties:
                closest = min(near_ties, key=lambda p: rec.predictions_ms[p])
                gap = rec.predictions_ms[closest] - selected_ms
                st.markdown(
                    f'<div class="notice"><b>Near-tie:</b> {DISPLAY[closest]} is only <b>{gap:.3f} ms</b> behind the '
                    f"lowest point prediction. That gap is smaller than the model's cross-validated MAE "
                    f'(<b>{typical_mae_ms:.2f} ms</b>), so these eligible configurations should be treated as '
                    f"practically indistinguishable at this model's typical error scale. The highlighted recommendation "
                    f'is the lowest point estimate, not a claim of statistically significant superiority.</div>',
                    unsafe_allow_html=True,
                )

        st.markdown("### Compare predictions")
        cols = st.columns(3)
        for col, profile in zip(cols, PROFILES):
            eligible = profile in rec.eligible
            selected = profile == rec.selected
            with col:
                cls = "metric-card winner" if selected else "metric-card"
                badge = "RECOMMENDED" if selected else ("ELIGIBLE" if eligible else "EXCLUDED")
                st.markdown(
                    f'<div class="{cls}"><span class="pill">{badge}</span><h3>{DISPLAY[profile]}</h3>'
                    f'<strong>{rec.predictions_ms[profile]:.2f} ms</strong>'
                    '<p class="muted">Predicted median TLS handshake</p></div>',
                    unsafe_allow_html=True,
                )

        table = pd.DataFrame(
            [
                {
                    "Configuration": DISPLAY[p],
                    "Predicted TLS (ms)": rec.predictions_ms[p],
                    "Eligible": "Yes" if p in rec.eligible else "No",
                    "Status": "Recommended" if p == rec.selected else ("Candidate" if p in rec.eligible else "Filtered"),
                }
                for p in PROFILES
            ]
        )
        st.dataframe(table, use_container_width=True, hide_index=True)

        st.markdown("### Why this recommendation?")
        overall_fastest = min(PROFILES, key=lambda p: (rec.predictions_ms[p], p))
        context_text = (
            f"For CPU {result['cpu']}%, RTT {result['rtt']} ms, bandwidth {result['bw']} Mbps and "
            f"packet loss {result['loss']:g}%"
        )
        if overall_fastest != rec.selected and overall_fastest not in rec.eligible:
            explanation = (
                f"{context_text}, **{DISPLAY[overall_fastest]}** has the lowest predicted latency overall "
                f"(**{rec.predictions_ms[overall_fastest]:.2f} ms**), but it is excluded by the selected security/peer "
                f"constraints. Among eligible configurations, **{DISPLAY[rec.selected]}** has the lowest point prediction "
                f"(**{rec.predictions_ms[rec.selected]:.2f} ms**) and is therefore highlighted."
            )
        else:
            explanation = (
                f"{context_text}, **{DISPLAY[rec.selected]}** has the lowest point prediction among the eligible "
                f"configurations (**{rec.predictions_ms[rec.selected]:.2f} ms**) and is therefore highlighted."
            )
        if near_ties and typical_mae_ms is not None:
            closest = min(near_ties, key=lambda p: rec.predictions_ms[p])
            gap = rec.predictions_ms[closest] - rec.predictions_ms[rec.selected]
            explanation += (
                f" **{DISPLAY[closest]}** is only **{gap:.3f} ms** slower by point estimate, which is below the "
                f"cross-validated MAE of **{typical_mae_ms:.2f} ms**. The model therefore does not provide strong "
                f"evidence that these two eligible profiles are meaningfully different in this context."
            )
        else:
            explanation += " It is the lowest-latency eligible profile according to the model's point predictions."
        st.markdown(explanation)

    with st.expander("Available configurations"):
        st.markdown(
            "**X25519** — classical elliptic-curve key agreement.\n\n"
            "**ML-KEM-768** — post-quantum key encapsulation profile measured in Phase 1C.\n\n"
            "**X25519 + ML-KEM-768** — hybrid profile combining classical and post-quantum key establishment."
        )

    with st.expander("Model & dataset notes"):
        if metrics is not None:
            st.markdown("#### Cross-validated model performance")
            m1, m2, m3, m4 = st.columns(4)
            metric_cards = [
                (m1, "MAE", f"{metrics['mae_ms']:.2f} ms", "Mean absolute prediction error"),
                (m2, "RMSE", f"{metrics['rmse_ms']:.2f} ms", "Root mean squared error"),
                (m3, "Selection accuracy", f"{metrics['selection_accuracy'] * 100:.1f}%", "Exact oracle-profile match"),
                (m4, "Mean regret", f"{metrics['mean_selection_regret_ms']:.3f} ms", "Latency penalty vs oracle choice"),
            ]
            for col, label, value, hint in metric_cards:
                with col:
                    st.markdown(
                        f'<div class="eval-card"><div class="label">{label}</div><div class="value">{value}</div>'
                        f'<div class="hint">{hint}</div></div>', unsafe_allow_html=True,
                    )
            st.caption(
                f"Evaluation: {metrics['grouped_cv_folds']}-fold GroupKFold · "
                f"{metrics['independent_scenarios']} independent scenarios · "
                f"{metrics['scenario_profile_rows']} scenario-profile rows."
            )
        else:
            st.info("Run `python prototype/train_model.py` to generate cross-validation metrics and the saved model artifact.")
        st.markdown("#### Training setup")
        st.caption("Model: RandomForestRegressor with 400 trees (random_state=42).")
        st.caption("Dataset: data/phase1c_dataset_v1/development_profile_summary.csv")
        st.caption("Training target: tls_median_success_ms. Evaluation uses GroupKFold by scenario_id so one runtime context cannot leak across folds.")
        st.caption("Phase 1C TLS timing includes network, protocol, certificate/cryptographic work and scheduling; it is not a pure cryptographic-operation benchmark.")


def render_dataset_replay_tab():
    st.title("Phase 1C Dataset Replay")
    st.caption(
        "Browse the frozen Phase 1C scenario plan and replay stored benchmark results. The animation represents the original "
        "client/server TLS exchange; this view never reruns stress-ng, NetEm, OpenSSL, or the benchmark probe."
    )

    try:
        catalog, catalog_source = load_scenario_catalog()
    except Exception as exc:
        st.error(f"Could not load the Phase 1C scenario catalog: {exc}")
        st.info("Place `prototype/` inside the CAACCS repository so `data/phase1c_experiment_plan.csv` and the finalized summary are available.")
        return

    dev_count = int((catalog["dataset_split"] == "development").sum())
    held_count = int((catalog["dataset_split"] == "held_out").sum())
    m1, m2, m3, m4 = st.columns(4)
    for col, label, value, hint in [
        (m1, "Planned scenarios", str(len(catalog)), "full factorial grid when plan is present"),
        (m2, "Development", str(dev_count), "measured + finalized"),
        (m3, "Held-out", str(held_count), "reserved / intentionally uncollected"),
        (m4, "Measured attempts", "1,800", "30 × 3 profiles × 20 repetitions"),
    ]:
        with col:
            st.markdown(
                f'<div class="eval-card"><div class="label">{label}</div><div class="value">{value}</div><div class="hint">{hint}</div></div>',
                unsafe_allow_html=True,
            )
    st.caption(f"Scenario catalog source: {catalog_source}")

    st.markdown("### Browse preset conditions")
    f1, f2, f3, f4, f5 = st.columns(5)
    with f1:
        cpu_filter = st.selectbox("CPU", ["All", 20, 50, 80], key="replay_cpu")
    with f2:
        rtt_filter = st.selectbox("RTT", ["All", 10, 50, 150], key="replay_rtt")
    with f3:
        bw_filter = st.selectbox("Bandwidth", ["All", 5, 100], key="replay_bw")
    with f4:
        loss_filter = st.selectbox("Packet loss", ["All", 0, 2], key="replay_loss")
    with f5:
        split_filter = st.selectbox("Split", ["All", "development", "held_out"], format_func=lambda x: "All" if x == "All" else ("Development" if x == "development" else "Held-out"), key="replay_split")

    filtered = catalog.copy()
    if cpu_filter != "All": filtered = filtered[filtered["cpu_load_target_pct"] == float(cpu_filter)]
    if rtt_filter != "All": filtered = filtered[filtered["rtt_target_ms"] == float(rtt_filter)]
    if bw_filter != "All": filtered = filtered[filtered["bandwidth_target_mbps"] == float(bw_filter)]
    if loss_filter != "All": filtered = filtered[filtered["packet_loss_target_pct"] == float(loss_filter)]
    if split_filter != "All": filtered = filtered[filtered["dataset_split"] == split_filter]

    if filtered.empty:
        st.info("No scenarios match these filters.")
        return

    st.caption("Select a scenario preset. 🔒 marks one of the six sealed held-out contexts.")
    scenario_ids = filtered["scenario_id"].astype(str).tolist()
    for row_start in range(0, len(scenario_ids), 6):
        cols = st.columns(6)
        for col, sid in zip(cols, scenario_ids[row_start:row_start + 6]):
            split = str(catalog.loc[catalog["scenario_id"].astype(str).eq(sid), "dataset_split"].iloc[0])
            label = f"{sid} 🔒" if split == "held_out" else sid
            with col:
                if st.button(label, key=f"scenario_{sid}", use_container_width=True, help="Reserved held-out scenario" if split == "held_out" else "Load stored development scenario"):
                    st.session_state.replay_selected = sid
                    st.session_state.replay_ready = None

    selected = st.session_state.replay_selected
    if selected is None or selected not in set(catalog["scenario_id"].astype(str)):
        selected = scenario_ids[0]
        st.session_state.replay_selected = selected

    ctx = scenario_context(catalog, selected)
    split = str(ctx["dataset_split"])
    status = '<span class="status-held">RESERVED · HELD-OUT</span>' if split == "held_out" else '<span class="status-ok">COLLECTED · DEVELOPMENT</span>'
    st.markdown(
        f'<div class="replay-context"><div>{status}</div><div class="sid">{selected}</div>'
        f'<div class="sub">CPU {ctx["cpu_load_target_pct"]:g}% · RTT {ctx["rtt_target_ms"]:g} ms · '
        f'Bandwidth {ctx["bandwidth_target_mbps"]:g} Mbps · Packet loss {ctx["packet_loss_target_pct"]:g}%</div></div>',
        unsafe_allow_html=True,
    )

    if split == "held_out":
        st.warning(
            "This scenario is one of the six sealed held-out contexts. Phase 1C deliberately did not collect it, so this prototype does not display or manufacture results for it."
        )
        st.session_state.replay_ready = None
        return

    if st.button("Replay Stored TLS Benchmark", key="replay_button", use_container_width=True):
        components.html(packet_animation_html(selected), height=185, scrolling=False)
        with st.spinner("Fetching validated stored results from the Phase 1C backend..."):
            time.sleep(1.15)
        st.session_state.replay_ready = selected

    if st.session_state.replay_ready != selected:
        st.info("Click **Replay Stored TLS Benchmark** to animate the original client/server exchange and load the recorded results below.")
        return

    summary = scenario_rows(selected)
    if summary.empty:
        st.error("This development scenario exists in the plan but no finalized summary rows were found.")
        return

    st.markdown("### Stored benchmark result")
    st.caption("Fetched from `data/phase1c_dataset_v1/development_profile_summary.csv`. No experiment is rerun in this tab.")

    context_cols = st.columns(5)
    context_values = [
        ("Scenario", selected),
        ("Profiles", str(summary["profile"].nunique())),
        ("Attempts", str(int(summary["attempts"].sum())) if "attempts" in summary.columns else "60"),
        ("Successes", str(int(summary["successes"].sum())) if "successes" in summary.columns else "60"),
        ("Observed RTT", f"{float(summary['rtt_observed_ms'].dropna().iloc[0]):.2f} ms" if "rtt_observed_ms" in summary.columns and summary["rtt_observed_ms"].notna().any() else "—"),
    ]
    for col, (label, value) in zip(context_cols, context_values):
        with col:
            st.metric(label, value)

    fastest_profile = summary.loc[summary["tls_median_success_ms"].idxmin(), "profile"]
    cards = st.columns(3)
    for col, profile in zip(cards, PROFILES):
        row = summary[summary["profile"].eq(profile)]
        with col:
            if row.empty:
                st.markdown(f'<div class="metric-card"><h3>{DISPLAY[profile]}</h3><p class="muted">No stored result</p></div>', unsafe_allow_html=True)
                continue
            r = row.iloc[0]
            cls = "metric-card winner" if profile == fastest_profile else "metric-card"
            badge = "LOWEST MEASURED MEDIAN" if profile == fastest_profile else "MEASURED"
            p95 = f"{float(r['tls_p95_nearest_rank_success_ms']):.2f} ms" if "tls_p95_nearest_rank_success_ms" in row.columns and pd.notna(r["tls_p95_nearest_rank_success_ms"]) else "—"
            max_v = f"{float(r['tls_max_success_ms']):.2f} ms" if "tls_max_success_ms" in row.columns and pd.notna(r["tls_max_success_ms"]) else "—"
            successes = f"{int(r['successes'])}/{int(r['attempts'])}" if "successes" in row.columns and "attempts" in row.columns else "20/20"
            st.markdown(
                f'<div class="{cls}"><span class="pill">{badge}</span><h3>{DISPLAY[profile]}</h3>'
                f'<strong>{float(r["tls_median_success_ms"]):.2f} ms</strong>'
                f'<p class="muted">Median TLS handshake</p><p class="muted">p95: <b>{p95}</b> · max: <b>{max_v}</b><br>successful: <b>{successes}</b></p></div>',
                unsafe_allow_html=True,
            )

    plot_df = summary[["profile", "tls_median_success_ms"]].copy()
    plot_df["Configuration"] = plot_df["profile"].map(DISPLAY)
    st.markdown("#### Measured median comparison")
    st.bar_chart(plot_df.set_index("Configuration")["tls_median_success_ms"], use_container_width=True)

    raw, raw_source = load_raw_scenario(selected)
    st.markdown("### Raw measurement preview")
    if raw is None:
        st.info(
            "The finalized 90-row summary is available, but the original `data/phase1c_raw/` batch was not found in this local checkout. "
            "Clone/pull the full CAACCS repository to enable the 60-trial preview."
        )
    else:
        preferred_cols = [
            "trial_order_in_scenario", "repetition", "profile", "tcp_ms", "tls_handshake_ms",
            "success", "negotiated_group", "cpu_observed_during_trial_pct_approx",
        ]
        show_cols = [c for c in preferred_cols if c in raw.columns]
        preview = raw[show_cols].head(12) if show_cols else raw.head(12)
        st.dataframe(preview, use_container_width=True, hide_index=True)
        st.caption(f"Raw source: {raw_source} · showing 12 of {len(raw)} stored measured TLS connections.")

    with st.expander("How this scenario was originally generated"):
        st.markdown(
            "1. Read the frozen scenario conditions from `phase1c_experiment_plan.csv`.\n"
            "2. Apply CPU contention and NetEm RTT/bandwidth/loss settings.\n"
            "3. Validate network conditions and shared-host CPU utilization.\n"
            "4. Run one excluded warm-up per profile.\n"
            "5. Run 60 randomized measured TLS 1.3 connections: 20 per profile.\n"
            "6. Save raw CSV + CPU samples + metadata, validate the batch, then aggregate the three scenario/profile summary rows."
        )
        st.caption("The replay tab visualizes stored output from this process; it intentionally does not execute privileged Linux benchmark controls live.")

    st.markdown("### How this feeds the ML selector")
    st.markdown(
        '<div class="notice"><b>Scenario context</b> + <b>candidate profile</b> → measured median TLS latency. '
        'Across the 30 development scenarios, this produces 90 scenario-profile rows used for grouped model training. '
        'The recommendation tab then predicts latency for each policy-eligible profile under a selected context.</div>',
        unsafe_allow_html=True,
    )


tab_recommend, tab_replay = st.tabs(["✦ ML Recommendation", "▣ Phase 1C Dataset Replay"])
with tab_recommend:
    render_recommendation_tab()
with tab_replay:
    render_dataset_replay_tab()

st.markdown("---")
st.caption("CAACCS prototype v0.5 · Development-data demonstration · Dataset replay uses stored Phase 1C results · Sealed held-out scenarios remain untouched.")
