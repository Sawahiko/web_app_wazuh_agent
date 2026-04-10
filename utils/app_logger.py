# utils/app_logger.py
import logging
import json
import hashlib
from datetime import datetime

class AppLogger:
    """General application events"""
    
    def __init__(self):
        self.logger = logging.getLogger('app')

    def _entry(self, event, **kwargs):
        return json.dumps({
            'event': event,
            'timestamp': datetime.utcnow().isoformat(),
            **kwargs
        })

    def log_session_start(self, session_id):
        self.logger.info(self._entry(
            'session_start',
            session_id=session_id
        ))

    def log_model_load(self, model_name, load_time, success, error=None):
        entry = self._entry(
            'model_load',
            model_name=model_name,
            load_time_seconds=round(load_time, 4),
            success=success
        )
        if success:
            self.logger.info(entry)
        else:
            self.logger.error(self._entry(
                'model_load_failed',
                model_name=model_name,
                error=error
            ))

    def log_error(self, error_type, message, session_id=None):
        self.logger.error(self._entry(
            'app_error',
            error_type=error_type,
            message=message,
            session_id=session_id
        ))


class PredictionLogger:
    """Model prediction events"""
    
    def __init__(self):
        self.logger = logging.getLogger('prediction')

    def _hash_name(self, name):
        """Hash name for privacy"""
        return hashlib.sha256(name.lower().encode()).hexdigest()[:12]

    def log_prediction(self, session_id, name, prediction,
                       confidence, duration, prediction_id):
        entry = json.dumps({
            'event': 'prediction',
            'timestamp': datetime.utcnow().isoformat(),
            'prediction_id': prediction_id,
            'session_id': session_id,
            'name_hash': self._hash_name(name),   # Privacy: hash the name
            'name_length': len(name),
            'prediction': prediction,
            'confidence': round(confidence, 4),
            'duration_ms': round(duration * 1000, 2),
            'low_confidence': confidence < 0.70
        })
        self.logger.info(entry)

        if confidence < 0.60:
            self.logger.warning(json.dumps({
                'event': 'very_low_confidence',
                'timestamp': datetime.utcnow().isoformat(),
                'prediction_id': prediction_id,
                'confidence': round(confidence, 4),
                'threshold': 0.60
            }))


class SecurityLogger:
    """Security-related events"""
    
    def __init__(self):
        self.logger = logging.getLogger('security')

    def log_threat_detected(self, raw_input, threat_type, severity, session_id):
        self.logger.error(json.dumps({
            'event': 'threat_detected',
            'timestamp': datetime.utcnow().isoformat(),
            'session_id': session_id,
            'threat_type': threat_type,
            'severity': severity,
            'input_snippet': raw_input[:50],   # Only first 50 chars
            'action_taken': 'request_blocked'
        }))

    def log_invalid_input(self, raw_input, reason, session_id):
        self.logger.warning(json.dumps({
            'event': 'invalid_input',
            'timestamp': datetime.utcnow().isoformat(),
            'session_id': session_id,
            'reason': reason,
            'input_length': len(raw_input)
        }))

    def log_empty_input(self, session_id):
        self.logger.warning(json.dumps({
            'event': 'empty_input',
            'timestamp': datetime.utcnow().isoformat(),
            'session_id': session_id
        }))

    def log_rate_limit(self, session_id, count):
        self.logger.error(json.dumps({
            'event': 'rate_limit_exceeded',
            'timestamp': datetime.utcnow().isoformat(),
            'session_id': session_id,
            'request_count': count,
            'action_taken': 'session_throttled'
        }))


class AuditLogger:
    """User action audit trail"""
    
    def __init__(self):
        self.logger = logging.getLogger('audit')

    def log_action(self, session_id, action, details=''):
        self.logger.info(json.dumps({
            'event': 'user_action',
            'timestamp': datetime.utcnow().isoformat(),
            'session_id': session_id,
            'action': action,
            'details': details
        }))
