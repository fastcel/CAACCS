from __future__ import annotations
import json
from pathlib import Path
import pandas as pd
import streamlit as st

from adaptive_selector.data import PROFILES, default_dataset_path
from adaptive_selector.model import load_model, predict_profiles
from adaptive_selector.selector import DISPLAY, recommend

st.set_page_config(page_title="CAACCS Adaptive Selector", page_icon="✦", layout="wide", initial_sidebar_state="collapsed")

st.markdown("""
<style>
.stApp { background: radial-gradient(circle at 70% 5%, #21104c 0, #09051b 42%, #05030f 100%); color:#f7f4ff; }
.block-container { max-width:1180px; padding-top:1.4rem; padding-bottom:3rem; }
[data-testid="stHeader"] { background: transparent; }
h1,h2,h3,p,label { color:#f7f4ff !important; }
.caaccs-nav {display:flex;justify-content:space-between;align-items:center;padding:.7rem 0 1.5rem;border-bottom:1px solid #35295b;margin-bottom:1.4rem}
.brand {font-weight:800;font-size:1.05rem}.brand span {color:#b9a3ff}
.pill {display:inline-block;padding:.28rem .62rem;border:1px solid #6d55bd;border-radius:999px;color:#cbbcff;font-size:.78rem;margin-right:.35rem}
.hero {background:linear-gradient(135deg,#28125d,#20104b);border:1px solid #5a43a4;border-radius:16px;padding:1.5rem 1.7rem;box-shadow:0 14px 40px #0006;margin-bottom:1rem}
.hero .eyebrow {color:#bda9ff;font-size:.8rem;text-transform:uppercase;letter-spacing:.12em}.hero h2 {margin:.25rem 0 .4rem;font-size:2rem}.muted {color:#b9afd0!important}
.metric-card {background:#100824;border:1px solid #382968;border-radius:14px;padding:1rem;height:100%}.metric-card strong{font-size:1.35rem}.winner{border-color:#8c6cff;box-shadow:0 0 0 1px #8c6cff55 inset}
.notice {background:#120a29;border-left:3px solid #8c6cff;padding:.8rem 1rem;border-radius:8px;color:#cfc5e6;margin:.7rem 0 1.2rem}
.stButton>button {background:linear-gradient(90deg,#6d48d8,#8c65ef);color:white;border:0;border-radius:10px;font-weight:700;min-height:44px}
.stButton>button:hover {border:0;color:white;filter:brightness(1.08)}
div[data-baseweb="select"]>div, .stNumberInput input {background:#100824!important;border-color:#3c2d68!important;color:white!important}
[data-testid="stDataFrame"] {border:1px solid #382968;border-radius:12px;overflow:hidden}
</style>
""", unsafe_allow_html=True)

st.markdown('<div class="caaccs-nav"><div class="brand">✦ <span>CAACCS</span> Adaptive Cryptography</div><div><span class="pill">ML Recommendation</span><span class="pill">Phase 1C</span></div></div>', unsafe_allow_html=True)

@st.cache_resource
def get_model():
    return load_model()

try:
    model = get_model()
except Exception as exc:
    st.error(f"Model could not be loaded/trained: {exc}")
    st.info("Run this prototype from the CAACCS repository root after installing prototype/requirements.txt.")
    st.stop()

if "result" not in st.session_state:
    st.session_state.result = None

st.title("Get a Recommendation")
st.caption("Describe the runtime context. CAACCS predicts TLS handshake latency for each candidate profile, then recommends the fastest profile that satisfies mandatory security and compatibility constraints.")

with st.form("context_form"):
    st.markdown("### System Context")
    c1,c2,c3,c4 = st.columns(4)
    with c1: cpu = st.select_slider("CPU load target", options=[20,50,80], value=50, format_func=lambda x:f"{x}%")
    with c2: rtt = st.select_slider("Network latency (RTT)", options=[10,50,150], value=50, format_func=lambda x:f"{x} ms")
    with c3: bw = st.select_slider("Bandwidth", options=[5,100], value=100, format_func=lambda x:f"{x} Mbps")
    with c4: loss = st.select_slider("Packet loss", options=[0.0,2.0], value=0.0, format_func=lambda x:f"{x:g}%")
    st.markdown("### Security & Compatibility")
    a,b = st.columns(2)
    with a: security = st.selectbox("Security requirement", ["Classical acceptable","Post-quantum required","Hybrid required"], index=1)
    with b: peer = st.selectbox("Peer support", ["All profiles","PQ capable","Hybrid capable","Classical only"], index=0)
    submitted = st.form_submit_button("Get ML Recommendation", use_container_width=True)

if submitted:
    preds = predict_profiles(model, cpu, rtt, bw, loss)
    try:
        rec = recommend(preds, security, peer)
        st.session_state.result = {"cpu":cpu,"rtt":rtt,"bw":bw,"loss":loss,"security":security,"peer":peer,"preds":preds,"rec":rec}
    except ValueError as exc:
        st.error(str(exc))
        st.session_state.result = None

result = st.session_state.result
if result:
    rec = result["rec"]
    st.markdown("---")
    st.markdown('<div class="hero"><div class="eyebrow">ML recommended configuration</div><h2>'+DISPLAY[rec.selected]+'</h2><p class="muted">Predicted median TLS handshake: <b>'+f'{rec.predictions_ms[rec.selected]:.2f} ms'+'</b></p></div>', unsafe_allow_html=True)
    st.markdown(f'<div class="notice">The ML model ranks predicted performance. Security and compatibility are mandatory filters, not weighted scores. <b>{len(rec.eligible)}</b> profile(s) were eligible for this request.</div>', unsafe_allow_html=True)

    st.markdown("### Compare predictions")
    cols = st.columns(3)
    for col, profile in zip(cols, PROFILES):
        eligible = profile in rec.eligible
        selected = profile == rec.selected
        with col:
            cls = "metric-card winner" if selected else "metric-card"
            badge = "RECOMMENDED" if selected else ("ELIGIBLE" if eligible else "EXCLUDED")
            st.markdown(f'<div class="{cls}"><span class="pill">{badge}</span><h3>{DISPLAY[profile]}</h3><strong>{rec.predictions_ms[profile]:.2f} ms</strong><p class="muted">Predicted median TLS handshake</p></div>', unsafe_allow_html=True)

    table = pd.DataFrame([{
        "Configuration": DISPLAY[p], "Predicted TLS (ms)": rec.predictions_ms[p],
        "Eligible": "Yes" if p in rec.eligible else "No",
        "Status": "Recommended" if p == rec.selected else ("Candidate" if p in rec.eligible else "Filtered")
    } for p in PROFILES])
    st.dataframe(table, use_container_width=True, hide_index=True)

    st.markdown("### Why this recommendation?")
    st.write(f"For CPU {result['cpu']}%, RTT {result['rtt']} ms, bandwidth {result['bw']} Mbps and packet loss {result['loss']:g}%, the model predicts **{DISPLAY[rec.selected]}** has the lowest median TLS handshake latency among profiles permitted by **{result['security']}** and **{result['peer']}**.")

with st.expander("Available configurations"):
    st.markdown("**X25519** — classical elliptic-curve key agreement.\n\n**ML-KEM-768** — post-quantum key encapsulation profile measured in Phase 1C.\n\n**X25519 + ML-KEM-768** — hybrid profile combining classical and post-quantum key establishment.")

with st.expander("Model & dataset notes"):
    metrics_path = Path(__file__).parent / "models" / "metrics.json"
    if metrics_path.exists():
        metrics = json.loads(metrics_path.read_text())
        st.json(metrics)
    st.caption(f"Dataset: {default_dataset_path()}")
    st.caption("Training target: tls_median_success_ms. Evaluation uses GroupKFold by scenario_id so rows from one runtime context do not leak across train/test folds.")
    st.caption("Phase 1C TLS timing includes network, protocol, certificate/cryptographic work and scheduling; it is not a pure cryptographic-operation benchmark.")

st.markdown("---")
st.caption("CAACCS prototype v0.1 · Development-data demonstration · Sealed held-out scenarios are not used by this application.")
