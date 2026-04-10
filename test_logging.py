#!/usr/bin/env python3
"""
test_logging.py – Simulate all logging cases
Run with: python test_logging.py
"""
import sys, os, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from utils.logging_config import setup_logging
setup_logging()

from utils.app_logger     import AppLogger, PredictionLogger, SecurityLogger, AuditLogger
from utils.security_utils import validate_name_input, scan_for_threats
from utils.alert_manager  import MetricsTracker, AlertManager

app_log   = AppLogger()
pred_log  = PredictionLogger()
sec_log   = SecurityLogger()
audit_log = AuditLogger()
metrics   = MetricsTracker()
alerts    = AlertManager(metrics)

def section(title):
    print(f"\n{'='*60}\n  {title}\n{'='*60}")

def ok(msg):  print(f"  ✓ {msg}")
def run(msg): print(f"  → {msg}")

# ── 1. App Events ──────────────────────────────────────────────────────────────
section("1. APP EVENTS")
for i in range(3):
    sid = f"sess_{i:03d}"
    app_log.log_session_start(sid)
    ok(f"Session started: {sid}")

app_log.log_model_load("naivebayesgendermodel", 2.34, success=True)
ok("Model load success")

app_log.log_model_load("naivebayesgendermodel", 0, success=False, error="File not found")
ok("Model load failure")

app_log.log_error("prediction_error", "CUDA out of memory", session_id="sess_001")
ok("App error logged")

# ── 2. Successful Predictions ─────────────────────────────────────────────────
section("2. PREDICTIONS")
names_male   = ["John", "James", "Michael", "Robert", "David"]
names_female = ["Alice", "Emma", "Sarah", "Maria", "Lisa"]
all_names    = [(n, "Male",   random.uniform(0.75, 0.99)) for n in names_male  ] + \
               [(n, "Female", random.uniform(0.75, 0.99)) for n in names_female]

for name, gender, conf in all_names:
    dur  = random.uniform(0.02, 0.15)
    p_id = f"pred_{random.randint(1000, 9999)}"
    pred_log.log_prediction("sess_001", name, gender, conf, dur, p_id)
    metrics.record_prediction(gender, conf, dur)
    ok(f"{name} → {gender} ({conf:.1%}, {dur*1000:.0f}ms)")

# ── 2b. Low-confidence predictions ───────────────────────────────────────────
section("2b. LOW CONFIDENCE PREDICTIONS")
for name in ["Kim", "Sam", "Alex", "Jordan"]:
    conf   = random.uniform(0.50, 0.65)
    gender = random.choice(["Male", "Female"])
    p_id   = f"pred_lc{random.randint(10, 99)}"
    pred_log.log_prediction("sess_002", name, gender, conf, 0.08, p_id)
    metrics.record_prediction(gender, conf, 0.08)
    ok(f"{name} → {gender} ({conf:.1%})  ⚠️ LOW CONFIDENCE")

# ── 3. Security – empty / invalid ────────────────────────────────────────────
section("3. SECURITY – EMPTY & INVALID INPUT")

sec_log.log_empty_input("sess_003")
ok("Logged empty_input")

invalid_cases = [
    ("123John", "Name should not contain numbers"),
    ("A",       "Name is too short"),
    ("x" * 60,  "Name is too long"),
    ("Jo@hn!",  "Invalid characters"),
]
for raw, reason in invalid_cases:
    _, msg = validate_name_input(raw)
    sec_log.log_invalid_input(raw, msg or reason, "sess_003")
    ok(f"Invalid: '{raw[:25]}' → {msg or reason}")

# ── 3b. Security – threat detection ──────────────────────────────────────────
section("3b. SECURITY – THREAT DETECTION")
attacks = [
    ("admin' OR '1'='1",             "SQL Injection – OR"),
    ("'; DROP TABLE users--",         "SQL Injection – DROP TABLE"),
    ("1' UNION SELECT * FROM users--","SQL Injection – UNION SELECT"),
    ("<script>alert('xss')</script>", "XSS – script tag"),
    ("<img src=x onerror=alert(1)>",  "XSS – onerror"),
    ("../../etc/passwd",              "Path Traversal"),
    ("; ls -la",                      "Command Injection"),
]
for payload, label in attacks:
    threats = scan_for_threats(payload)
    if threats:
        for t in threats:
            sec_log.log_threat_detected(payload, t['type'], t['severity'], "sess_attacker")
            metrics.record_security_incident(t['type'], t['severity'])
        ok(f"Blocked [{label}]: '{payload[:35]}'")
    else:
        # validate_name_input as second gate
        _, msg = validate_name_input(payload)
        sec_log.log_invalid_input(payload, msg, "sess_attacker")
        ok(f"Rejected [{label}]: '{payload[:35]}'")

# ── 4. Rate Limiting ─────────────────────────────────────────────────────────
section("4. RATE LIMITING")
sec_log.log_rate_limit("sess_flood", 31)
ok("Rate limit exceeded logged (31 requests in session)")

# ── 5. Audit Trail ────────────────────────────────────────────────────────────
section("5. AUDIT TRAIL")
audit_actions = [
    ("sess_001", "prediction",      "Predicted Male for 'John' (id=pred_1001)"),
    ("sess_001", "page_view",       "User opened Gender Classifier page"),
    ("sess_002", "prediction",      "Predicted Female for 'Alice' (id=pred_1002)"),
    ("sess_002", "history_view",    "User viewed session prediction history"),
    ("sess_003", "invalid_attempt", "User submitted invalid input: '123John'"),
    ("sess_attacker", "blocked",    "Security threat detected and blocked"),
]
for sid, action, details in audit_actions:
    audit_log.log_action(sid, action, details)
    ok(f"[{sid}] {action}: {details[:45]}")

# ── 6. Alert Checks ───────────────────────────────────────────────────────────
section("6. ALERT CHECKS")

# Force low-confidence scenario → trigger alert
run("Forcing low average confidence scenario ...")
for _ in range(20):
    metrics.record_prediction("Female", random.uniform(0.40, 0.58), 0.05)

# Force slow response scenario → trigger alert
run("Forcing slow response scenario ...")
for _ in range(10):
    metrics.record_prediction("Male", 0.90, random.uniform(0.6, 1.2))  # 600-1200ms

# Security incidents already at 7 from above → triggers high_security_incidents
run("Running alert checks ...")
alerts.check_alerts()
ok("Alert check complete – see logs/alert.log")

# ── 7. App Errors ─────────────────────────────────────────────────────────────
section("7. APP ERRORS")
errors = [
    ("ModelNotFound",  "Model file missing at models/naivebayesgendermodel.pkl"),
    ("VectorizerError","CountVectorizer transform failed: input shape mismatch"),
    ("MemoryError",    "Cannot allocate 4GB for model weights"),
    ("TimeoutError",   "Prediction timed out after 30s"),
]
for etype, emsg in errors:
    app_log.log_error(etype, emsg, "sess_001")
    metrics.record_error()
    ok(f"[{etype}] {emsg[:50]}")

# ── 8. Slow Predictions ───────────────────────────────────────────────────────
section("8. SLOW PREDICTIONS")
slow_names = ["Bartholomew", "Christophe", "Alexandrina"]
for name in slow_names:
    dur  = random.uniform(0.8, 2.5)    # 800ms – 2500ms
    conf = random.uniform(0.70, 0.90)
    p_id = f"pred_slow{random.randint(10,99)}"
    pred_log.log_prediction("sess_slow", name, "Male", conf, dur, p_id)
    metrics.record_prediction("Male", conf, dur)
    ok(f"{name}  ⏱  {dur*1000:.0f}ms  ({conf:.1%})")

# ── Summary ───────────────────────────────────────────────────────────────────
section("SUMMARY")
print(f"""
  Total predictions logged : {metrics.total_predictions}
  Total security incidents : {metrics.total_security_incidents}
  Total errors             : {metrics.total_errors}
  Total sessions           : {metrics.total_sessions}
  Average confidence       : {metrics.get_avg_confidence():.1%}
  Average duration         : {metrics.get_avg_duration_ms():.1f} ms

  Log files written:
    logs/app.log
    logs/prediction.log
    logs/security.log
    logs/audit.log
    logs/alert.log
    logs/errors.log
""")
print("="*60)
print("  ✓ ALL TESTS COMPLETE")
print("="*60)
print("\n  Run the app:   streamlit run app.py")
print("  Dashboard:     http://localhost:8501")
print("  Monitoring:    http://localhost:8501/01_📊_Monitoring")
print()
