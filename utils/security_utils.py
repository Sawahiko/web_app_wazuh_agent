# utils/security_utils.py
import re

# Patterns to detect injection in name field
THREAT_PATTERNS = {
    'sql_injection': [
        r"('\s*(OR|AND)\s*')",
        r"(;?\s*DROP\s+TABLE)",
        r"(UNION.*SELECT)",
        r"(--|\#)",
        r"(';?\s*DELETE)",
    ],
    'xss': [
        r"<script.*?>",
        r"javascript:",
        r"on\w+\s*=",
        r"<iframe",
    ],
    'command_injection': [
        r"(;|\||\`|\$\()",
        r"(&&|\|\|)",
        r"\.\./",
    ]
}

SEVERITY = {
    'sql_injection': 'critical',
    'xss': 'high',
    'command_injection': 'critical'
}

def scan_for_threats(text):
    """Scan input text for known attack patterns"""
    threats = []
    for threat_type, patterns in THREAT_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, text, re.IGNORECASE):
                threats.append({
                    'type': threat_type,
                    'severity': SEVERITY[threat_type],
                    'pattern': pattern
                })
                break   # One match per threat type is enough
    return threats

def validate_name_input(name):
    """
    Validate that a name input is reasonable.
    Returns: (is_valid: bool, error_message: str)
    """
    name = name.strip()

    if not name:
        return False, "Name cannot be empty"

    if len(name) < 2:
        return False, "Name is too short (minimum 2 characters)"

    if len(name) > 50:
        return False, "Name is too long (maximum 50 characters)"

    if not re.match(r"^[A-Za-z\s'\-\.]+$", name):
        return False, "Name should contain only letters, spaces, hyphens, or apostrophes"

    if re.search(r"\d", name):
        return False, "Name should not contain numbers"

    return True, ""
