# pages/01_📊_Monitoring.py
"""
Monitoring Dashboard – reads log files from logs/ directory
"""
import streamlit as st
import json
import os
import re
import time
import psutil
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from datetime import datetime, timedelta

st.set_page_config(
    page_title="Monitoring Dashboard",
    page_icon="📊",
    layout="wide"
)

LOG_DIR = "logs"

# ── Helpers ───────────────────────────────────────────────────────────────────

def read_log(filename, max_lines=2000):
    """Read a log file and parse JSON entries"""
    path = os.path.join(LOG_DIR, filename)
    entries = []
    if not os.path.exists(path):
        return entries
    try:
        with open(path, 'r', encoding='utf-8') as f:
            lines = f.readlines()[-max_lines:]
        for line in lines:
            line = line.strip()
            idx  = line.find('{')
            if idx >= 0:
                try:
                    entries.append(json.loads(line[idx:]))
                except json.JSONDecodeError:
                    pass
    except Exception:
        pass
    return entries

def log_size(filename):
    path = os.path.join(LOG_DIR, filename)
    if not os.path.exists(path):
        return "—"
    kb = os.path.getsize(path) / 1024
    return f"{kb:.1f} KB" if kb < 1024 else f"{kb/1024:.2f} MB"

# ── Load all logs ─────────────────────────────────────────────────────────────

predictions  = read_log("prediction.log")
security_evs = read_log("security.log")
alerts       = read_log("alert.log")
app_events   = read_log("app.log")
audit_events = read_log("audit.log")

# ── Header ────────────────────────────────────────────────────────────────────

st.title("📊 Monitoring Dashboard")
st.caption(f"Auto-refreshes every 10 seconds  •  Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
st.markdown("---")

# ── Overview Metrics ──────────────────────────────────────────────────────────

m1, m2, m3, m4, m5 = st.columns(5)

total_preds   = len(predictions)
male_count    = sum(1 for p in predictions if p.get('prediction') == 'Male')
female_count  = sum(1 for p in predictions if p.get('prediction') == 'Female')
sec_count     = len(security_evs)
alert_count   = len(alerts)

m1.metric("📈 Total Predictions", total_preds)
m2.metric("👨 Male",   male_count,
          delta=f"{male_count/total_preds*100:.1f}%" if total_preds else None)
m3.metric("👩 Female", female_count,
          delta=f"{female_count/total_preds*100:.1f}%" if total_preds else None)
m4.metric("🔒 Security Events", sec_count,
          delta_color="inverse")
m5.metric("🚨 Alerts Triggered", alert_count,
          delta_color="inverse")

st.markdown("---")

# ── System Resources ──────────────────────────────────────────────────────────

st.subheader("🖥️ System Resources")
r1, r2, r3 = st.columns(3)

cpu = psutil.cpu_percent(interval=1)
mem = psutil.virtual_memory()
dsk = psutil.disk_usage('/')

def resource_bar(label, value, col):
    color = "🟢" if value < 60 else ("🟡" if value < 80 else "🔴")
    col.metric(f"{color} {label}", f"{value:.1f}%")
    col.progress(value / 100)

resource_bar("CPU Usage",    cpu,                     r1)
resource_bar("Memory Usage", mem.percent,             r2)
resource_bar("Disk Usage",   dsk.percent,             r3)

st.markdown("---")

# ── Charts ────────────────────────────────────────────────────────────────────

row1_left, row1_right = st.columns(2)

# Chart 1: Male / Female distribution
with row1_left:
    st.subheader("🥧 Prediction Distribution")
    if total_preds > 0:
        fig = px.pie(
            values=[male_count, female_count],
            names=["Male 👨", "Female 👩"],
            color_discrete_sequence=["#3b82f6", "#ec4899"],
            hole=0.35
        )
        fig.update_layout(margin=dict(t=0, b=0, l=0, r=0), height=280)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No predictions yet.")

# Chart 2: Confidence distribution
with row1_right:
    st.subheader("📉 Confidence Distribution")
    confs = [p.get('confidence', 0) for p in predictions if 'confidence' in p]
    if confs:
        fig = px.histogram(
            x=confs, nbins=20,
            labels={"x": "Confidence", "y": "Count"},
            color_discrete_sequence=["#8b5cf6"]
        )
        fig.add_vline(x=0.70, line_dash="dash", line_color="red",
                      annotation_text="70% threshold")
        fig.update_layout(margin=dict(t=0, b=0), height=280)
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No predictions yet.")

# Chart 3: Predictions over time
st.subheader("📈 Predictions Over Time")
if predictions:
    df_pred = pd.DataFrame(predictions)
    df_pred['ts'] = pd.to_datetime(df_pred['timestamp'], errors='coerce', utc=True)
    df_pred = df_pred.dropna(subset=['ts'])
    if not df_pred.empty:
        df_pred['minute'] = df_pred['ts'].dt.floor('min')
        per_min = df_pred.groupby(['minute', 'prediction']).size().reset_index(name='count')
        fig = px.bar(
            per_min, x='minute', y='count', color='prediction',
            barmode='stack',
            color_discrete_map={"Male": "#3b82f6", "Female": "#ec4899"},
            labels={"minute": "Time", "count": "Predictions"}
        )
        fig.update_layout(height=280, margin=dict(t=0, b=0))
        st.plotly_chart(fig, use_container_width=True)
else:
    st.info("No predictions yet.")

st.markdown("---")

# ── Recent Predictions Table ──────────────────────────────────────────────────

st.subheader("🤖 Recent Predictions")
if predictions:
    rows = []
    for p in reversed(predictions[-50:]):
        rows.append({
            "Timestamp":    p.get('timestamp', '')[:19].replace('T', ' '),
            "ID":           p.get('prediction_id', '—'),
            "Session":      p.get('session_id', '—'),
            "Prediction":   f"{'👨' if p.get('prediction')=='Male' else '👩'} {p.get('prediction','')}",
            "Confidence":   f"{p.get('confidence',0):.1%}",
            "Duration(ms)": f"{p.get('duration_ms',0):.1f}",
            "Low Conf ⚠️":  "⚠️" if p.get('low_confidence') else ""
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, height=280)
else:
    st.info("No predictions logged yet.")

st.markdown("---")

# ── Recent Alerts ─────────────────────────────────────────────────────────────

st.subheader("🚨 Recent Alerts")
if alerts:
    SEV_COLOR = {"critical": "🔴", "high": "🟠", "medium": "🟡", "low": "🟢"}
    for a in reversed(alerts[-10:]):
        sev = a.get('severity', 'low')
        col = SEV_COLOR.get(sev, '⚪')
        ts  = a.get('timestamp', '')[:19].replace('T', ' ')
        st.markdown(
            f"""
            <div style="border-left:4px solid {'#dc2626' if sev=='critical'
                        else '#f59e0b' if sev in ('high','medium') else '#10b981'};
                        padding:10px 15px;margin-bottom:8px;
                        background:#1e293b;border-radius:4px;">
                <b>{col} [{sev.upper()}]</b>&nbsp;&nbsp;{a.get('message','')}<br>
                <small style="color:#94a3b8;">
                    Rule: {a.get('rule','—')} &nbsp;|&nbsp;
                    Value: {a.get('value','—')} &nbsp;|&nbsp;
                    Threshold: {a.get('threshold','—')} &nbsp;|&nbsp;
                    {ts}
                </small>
            </div>
            """,
            unsafe_allow_html=True
        )
else:
    st.success("✅ No alerts triggered.")

st.markdown("---")

# ── Security Events ───────────────────────────────────────────────────────────

st.subheader("🔒 Security Events")
if security_evs:
    rows = []
    for e in reversed(security_evs[-30:]):
        rows.append({
            "Timestamp":  e.get('timestamp', '')[:19].replace('T', ' '),
            "Event":      e.get('event', ''),
            "Type":       e.get('threat_type', e.get('event', '—')),
            "Severity":   e.get('severity', '—'),
            "Session":    e.get('session_id', '—'),
            "Input":      e.get('input_snippet', e.get('reason', '—')),
            "Action":     e.get('action_taken', '—'),
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, height=250)
else:
    st.success("✅ No security events logged.")

st.markdown("---")

# ── Log File Status ───────────────────────────────────────────────────────────

st.subheader("📁 Log File Status")
log_files = ['app.log', 'prediction.log', 'security.log',
             'audit.log', 'alert.log', 'errors.log']
cols = st.columns(len(log_files))
for col, lf in zip(cols, log_files):
    path  = os.path.join(LOG_DIR, lf)
    exists = os.path.exists(path)
    col.metric(
        lf,
        log_size(lf) if exists else "missing",
        delta="✅" if exists else "❌",
        delta_color="normal" if exists else "inverse"
    )

# ── Audit Trail ───────────────────────────────────────────────────────────────

with st.expander("📋 Audit Trail (last 20 events)"):
    if audit_events:
        rows = []
        for e in reversed(audit_events[-20:]):
            rows.append({
                "Timestamp": e.get('timestamp','')[:19].replace('T',' '),
                "Session":   e.get('session_id','—'),
                "Action":    e.get('action','—'),
                "Details":   e.get('details','—'),
            })
        st.dataframe(pd.DataFrame(rows), use_container_width=True)
    else:
        st.info("No audit events yet.")

# ── Auto-refresh ──────────────────────────────────────────────────────────────

time.sleep(0.1)   # tiny yield for Streamlit
st.markdown(
    """
    <script>
        setTimeout(function(){ window.location.reload() }, 10000);
    </script>
    """,
    unsafe_allow_html=True
)
