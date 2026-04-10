# app.py  –  Gender Classifier with full logging
import streamlit as st
import joblib
import os
import json
import re
import uuid
import time
import hashlib
import pandas as pd
from PIL import Image
from datetime import datetime

# ── Logging setup (must come first) ──────────────────────────────────────────
from utils.logging_config import setup_logging
setup_logging()

from utils.app_logger   import AppLogger, PredictionLogger, SecurityLogger, AuditLogger
from utils.security_utils import validate_name_input, scan_for_threats
from utils.alert_manager  import MetricsTracker, AlertManager

# ── Global singletons (shared across Streamlit reruns via cache) ──────────────
@st.cache_resource
def get_loggers():
    return AppLogger(), PredictionLogger(), SecurityLogger(), AuditLogger()

@st.cache_resource
def get_metrics():
    m = MetricsTracker()
    return m, AlertManager(m)

@st.cache_resource
def load_models():
    app_log, *_ = get_loggers()
    try:
        t0 = time.time()
        cv  = joblib.load(open("models/gender_vectorizer.pkl",    "rb"))
        clf = joblib.load(open("models/naivebayesgendermodel.pkl", "rb"))
        app_log.log_model_load("naivebayesgendermodel", time.time() - t0, True)
        return cv, clf
    except Exception as e:
        app_log.log_model_load("naivebayesgendermodel", 0, False, str(e))
        return None, None

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Gender Classifier",
    page_icon="🧬",
    layout="centered"
)

# ── Sub-functions ─────────────────────────────────────────────────────────────
def predict_gender(name, cv, clf):
    """Run inference and return (gender, confidence, duration_s)"""
    t0   = time.time()
    vect = cv.transform([name.lower()]).toarray()
    res  = clf.predict(vect)
    prob = clf.predict_proba(vect)
    dur  = time.time() - t0
    gender     = "Male" if res[0] == 1 else "Female"
    confidence = float(max(prob[0]))
    return gender, confidence, dur

def load_image(path):
    try:
        return Image.open(path) if os.path.exists(path) else None
    except Exception:
        return None

def make_pred_id(name):
    return hashlib.md5(f"{name}{datetime.now().isoformat()}".encode()).hexdigest()[:8]

# ── Session initialisation ────────────────────────────────────────────────────
if "session_id" not in st.session_state:
    sid = str(uuid.uuid4())[:8]
    st.session_state.session_id = sid
    app_log, _, _, _ = get_loggers()
    app_log.log_session_start(sid)
    metrics, _ = get_metrics()
    metrics.record_session()

if "pred_count"   not in st.session_state: st.session_state.pred_count   = 0
if "pred_history" not in st.session_state: st.session_state.pred_history = []

# ── Main ─────────────────────────────────────────────────────────────────────
def main():
    app_log, pred_log, sec_log, audit_log = get_loggers()
    metrics, alert_mgr = get_metrics()

    # ── Header ────────────────────────────────────────────────────────────────
    st.title("🧬 Gender Classifier App")
    st.caption("Predict gender from a first name using a Naive-Bayes model")
    st.markdown("---")

    # ── Load models ────────────────────────────────────────────────────────────
    cv, clf = load_models()
    if cv is None:
        st.error("❌ Models not found. Please run:  `python train_model.py`")
        return

    # ── Input ─────────────────────────────────────────────────────────────────
    col_in, col_btn = st.columns([4, 1])
    with col_in:
        name = st.text_input("🔤 Enter a Name",
                             placeholder="e.g. Alice, John, Sarah …",
                             max_chars=50)
    with col_btn:
        st.write("")
        st.write("")
        clicked = st.button("🔍 Predict", use_container_width=True)

    # ── Guard: only run when button is clicked ─────────────────────────────────
    if not clicked:
        _show_history()
        return

    session_id = st.session_state.session_id

    # ── 1. Empty / placeholder check ──────────────────────────────────────────
    if not name or name.strip() in ("", "Type Here"):
        st.warning("⚠️ Please enter a name first.")
        sec_log.log_empty_input(session_id)
        return

    # ── 2. Rate-limit (30 predictions per session) ────────────────────────────
    if st.session_state.pred_count >= 30:
        sec_log.log_rate_limit(session_id, st.session_state.pred_count)
        st.error("🚫 Rate limit reached for this session (30 predictions).")
        return

    # ── 3. Threat scan ────────────────────────────────────────────────────────
    threats = scan_for_threats(name)
    if threats:
        for t in threats:
            sec_log.log_threat_detected(name, t['type'], t['severity'], session_id)
            metrics.record_security_incident(t['type'], t['severity'])
        st.error("🚫 Security violation detected – input blocked.")
        alert_mgr.check_alerts()
        return

    # ── 4. Validate ───────────────────────────────────────────────────────────
    is_valid, err_msg = validate_name_input(name)
    if not is_valid:
        sec_log.log_invalid_input(name, err_msg, session_id)
        st.warning(f"⚠️ {err_msg}")
        return

    # ── 5. Predict ────────────────────────────────────────────────────────────
    with st.spinner("Predicting …"):
        try:
            gender, confidence, duration = predict_gender(name, cv, clf)
            pred_id = make_pred_id(name)

            # Log prediction
            pred_log.log_prediction(
                session_id  = session_id,
                name        = name,
                prediction  = gender,
                confidence  = confidence,
                duration    = duration,
                prediction_id = pred_id
            )

            # Audit
            audit_log.log_action(
                session_id = session_id,
                action     = "prediction",
                details    = f"Predicted {gender} for '{name.title()}' "
                             f"(confidence={confidence:.2%}, id={pred_id})"
            )

            # Metrics + alerts
            metrics.record_prediction(gender, confidence, duration)
            alert_mgr.check_alerts()

            # Session state
            st.session_state.pred_count += 1
            st.session_state.pred_history.append({
                "Time":       datetime.now().strftime("%H:%M:%S"),
                "Name":       name.title(),
                "Prediction": f"{'👨' if gender=='Male' else '👩'} {gender}",
                "Confidence": f"{confidence:.1%}",
                "ID":         pred_id
            })

        except Exception as e:
            app_log.log_error("prediction_error", str(e), session_id)
            metrics.record_error()
            st.error(f"❌ Prediction failed: {e}")
            return

    # ── 6. Display result ─────────────────────────────────────────────────────
    st.markdown("---")
    emoji = "👨" if gender == "Male" else "👩"
    color = "blue" if gender == "Male" else "red"
    st.markdown(
        f"<h2 style='color:{color}'>{emoji} {name.title()} → {gender}</h2>",
        unsafe_allow_html=True
    )

    c1, c2, c3 = st.columns(3)
    c1.metric("Prediction",   f"{emoji} {gender}")
    c2.metric("Confidence",   f"{confidence:.1%}")
    c3.metric("Response Time", f"{duration*1000:.0f} ms")

    # Confidence bar
    bar_color = "#3b82f6" if gender == "Male" else "#ec4899"
    st.markdown(
        f"""
        <div style="background:#e5e7eb;border-radius:8px;height:18px;width:100%">
            <div style="background:{bar_color};width:{confidence*100:.1f}%;
                        height:18px;border-radius:8px;text-align:center;
                        color:white;font-size:12px;line-height:18px">
                {confidence*100:.1f}%
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    # Low-confidence warning
    if confidence < 0.70:
        st.warning(f"⚠️ Low confidence ({confidence:.1%}). "
                   "The model is uncertain – result may be less accurate.")

    # Image (optional)
    img_path = f"images/{'male' if gender=='Male' else 'female'}.png"
    img = load_image(img_path)
    if img:
        st.image(img, width=180)

    # ── Session history ───────────────────────────────────────────────────────
    _show_history()


def _show_history():
    """Display the current session's prediction history"""
    hist = st.session_state.get("pred_history", [])
    if not hist:
        return
    st.markdown("---")
    st.subheader("📋 Session Predictions")
    st.dataframe(pd.DataFrame(hist), use_container_width=True)

    # Footer
    st.markdown("---")
    col1, col2 = st.columns(2)
    col1.caption(f"🔑 Session: `{st.session_state.session_id}`")
    col2.caption(f"🔢 Predictions this session: {st.session_state.pred_count}")


if __name__ == "__main__":
    main()
