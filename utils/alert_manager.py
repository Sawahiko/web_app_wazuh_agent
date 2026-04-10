# utils/alert_manager.py
import logging
import json
import time
import psutil
from datetime import datetime
from collections import deque

alert_logger = logging.getLogger('alert')


class MetricsTracker:
    """Track runtime metrics"""
    
    def __init__(self):
        self.total_predictions = 0
        self.total_sessions = 0
        self.total_security_incidents = 0
        self.total_errors = 0

        self.prediction_times = deque(maxlen=500)     # timestamps
        self.security_events  = deque(maxlen=100)     # {timestamp, type, severity}
        self.confidence_scores = deque(maxlen=500)    # floats
        self.durations_ms      = deque(maxlen=500)    # floats

    def record_prediction(self, prediction, confidence, duration):
        self.total_predictions += 1
        self.prediction_times.append(time.time())
        self.confidence_scores.append(confidence)
        self.durations_ms.append(duration * 1000)

    def record_security_incident(self, threat_type, severity):
        self.total_security_incidents += 1
        self.security_events.append({
            'timestamp': datetime.utcnow().isoformat(),
            'type': threat_type,
            'severity': severity
        })

    def record_error(self):
        self.total_errors += 1

    def record_session(self):
        self.total_sessions += 1

    def get_avg_confidence(self):
        scores = list(self.confidence_scores)
        return sum(scores) / len(scores) if scores else 0.0

    def get_avg_duration_ms(self):
        durations = list(self.durations_ms)
        return sum(durations) / len(durations) if durations else 0.0

    def get_recent_security_events(self, window_seconds=300):
        cutoff = time.time() - window_seconds
        return [
            e for e in self.security_events
            if e.get('_ts', time.time()) > cutoff
        ]


class AlertManager:
    """Check metrics and write alerts to alert.log"""
    
    RULES = {
        'low_avg_confidence': {
            'threshold': 0.60,
            'severity': 'medium',
            'message': 'Average prediction confidence dropped below 60%'
        },
        'slow_avg_response': {
            'threshold': 500,           # ms
            'severity': 'medium',
            'message': 'Average response time exceeded 500ms'
        },
        'high_security_incidents': {
            'threshold': 5,             # in last 5 minutes
            'severity': 'critical',
            'message': 'Multiple security incidents in the last 5 minutes'
        },
        'high_cpu': {
            'threshold': 80,
            'severity': 'high',
            'message': 'CPU usage exceeded 80%'
        },
        'high_memory': {
            'threshold': 85,
            'severity': 'high',
            'message': 'Memory usage exceeded 85%'
        },
    }

    def __init__(self, metrics: MetricsTracker):
        self.metrics = metrics
        self.cooldown = {}          # {rule: last_triggered_timestamp}
        self.COOLDOWN_SEC = 300     # 5-minute cooldown per rule

    def _should_fire(self, rule):
        last = self.cooldown.get(rule, 0)
        return time.time() - last > self.COOLDOWN_SEC

    def _fire(self, rule, value):
        if not self._should_fire(rule):
            return
        self.cooldown[rule] = time.time()

        info = self.RULES[rule]
        entry = json.dumps({
            'event': 'alert',
            'timestamp': datetime.utcnow().isoformat(),
            'rule': rule,
            'severity': info['severity'],
            'message': info['message'],
            'value': round(value, 4),
            'threshold': info['threshold'],
            'status': 'triggered'
        })
        alert_logger.warning(entry)

    def check_alerts(self):
        """Run all alert checks"""
        # Confidence
        avg_conf = self.metrics.get_avg_confidence()
        if avg_conf > 0 and avg_conf < self.RULES['low_avg_confidence']['threshold']:
            self._fire('low_avg_confidence', avg_conf)

        # Response time
        avg_dur = self.metrics.get_avg_duration_ms()
        if avg_dur > self.RULES['slow_avg_response']['threshold']:
            self._fire('slow_avg_response', avg_dur)

        # Security incidents in last 5 minutes
        recent = len(self.metrics.get_recent_security_events(300))
        if recent >= self.RULES['high_security_incidents']['threshold']:
            self._fire('high_security_incidents', recent)

        # System resources
        cpu = psutil.cpu_percent(interval=None)
        if cpu > self.RULES['high_cpu']['threshold']:
            self._fire('high_cpu', cpu)

        mem = psutil.virtual_memory().percent
        if mem > self.RULES['high_memory']['threshold']:
            self._fire('high_memory', mem)
