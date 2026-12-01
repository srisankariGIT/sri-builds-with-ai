"""Provider-independent, safe conversation helpers for MOMent AI.

These helpers manage draft state only. They never write to the database.
Natural-language date/time interpretation remains the responsibility of a
trusted parser/provider; Django must validate the final datetime before save.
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
CONFIRM_PATTERNS = (r"\b(yes|confirm|save it|save this|go ahead|that's right|correct)\b",)
CANCEL_PATTERNS = (r"\b(no|cancel|discard|don't save|do not save|forget it)\b",)


def _normalise(message):
    return re.sub(r"\s+", " ", (message or "").strip().lower())


def detect_intent(message):
    """Return a conservative intent label without calling an external model."""
    text = _normalise(message)
    if not text:
        return "unknown"
    if any(re.search(pattern, text) for pattern in LIST_PATTERNS):
        return "list"
    if any(re.search(pattern, text) for pattern in CREATE_PATTERNS):
        return "create"
    return "unknown"


def detect_confirmation(message):
    """Classify an explicit confirmation/cancellation; ambiguous text stays pending."""
    text = _normalise(message)
    if not text:
        return "unclear"
    if any(re.fullmatch(pattern, text) for pattern in CANCEL_PATTERNS):
        return "cancel"
    if any(re.fullmatch(pattern, text) for pattern in CONFIRM_PATTERNS):
        return "confirm"
    return "unclear"


def merge_draft(existing, updates):
    """Merge non-empty user-provided fields into an unsaved draft.

    Missing values are retained; empty values never erase existing information.
    The caller must validate types, ownership, future datetime and category.
    """
    allowed = {"title", "description", "category", "remind_at"}
    merged = {key: value for key, value in (existing or {}).items() if key in allowed}
    for key, value in (updates or {}).items():
        if key in allowed and value is not None and str(value).strip():
            merged[key] = value
    return merged


def missing_draft_fields(draft):
    """Return essential fields still needed before presenting a confirmation."""
    draft = draft or {}
    missing = []
    if not str(draft.get("title") or "").strip():
        missing.append("title")
    if not str(draft.get("remind_at") or "").strip():
        missing.append("date_time")
    return missing


def conversation_decision(message, pending_draft=None):
    """Return a safe next-step label; never saves or confirms a draft implicitly."""
    if pending_draft:
        confirmation = detect_confirmation(message)
        if confirmation == "confirm":
            return {"decision": "confirm_pending", "draft": pending_draft}
        if confirmation == "cancel":
            return {"decision": "cancel_pending", "draft": None}
        return {
            "decision": "refine_pending",
            "draft": merge_draft(pending_draft, {}),
            "needs_clarification": bool(missing_draft_fields(pending_draft)),
        }

    intent = detect_intent(message)
    if intent == "create":
        return {"decision": "prepare_draft", "draft": None}
    if intent == "list":
        return {"decision": "list_reminders", "draft": None}
    return {"decision": "clarify_intent", "draft": None}
