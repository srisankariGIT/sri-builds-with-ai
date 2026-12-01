"""Small, provider-independent intent router for MOMent AI.

This first milestone intentionally supports read-only reminder lookup and safe
routing. It does not create or modify database records.
"""

import re


LIST_PATTERNS = (
    r"\b(show|list|view|display)\b.*\b(reminders?|tasks?)\b",
    r"\b(my|upcoming|pending)\s+(reminders?|tasks?)\b",
    r"\bwhat\s+(are|is)\s+my\s+(reminders?|tasks?)\b",
)
CREATE_PATTERNS = (
    r"\b(remind me|reminder|schedule|don't forget|do not forget)\b",
    r"\bremember to\b",
)


def detect_intent(message):
    """Return a conservative intent label without calling an external model."""
    text = re.sub(r"\s+", " ", (message or "").strip().lower())
    if not text:
        return "unknown"
    if any(re.search(pattern, text) for pattern in LIST_PATTERNS):
        return "list"
    if any(re.search(pattern, text) for pattern in CREATE_PATTERNS):
        return "create"
    return "unknown"
