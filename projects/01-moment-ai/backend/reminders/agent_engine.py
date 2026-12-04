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
NEW_REMINDER_PATTERNS = (
    r"\b(?:another|one more|a second|next)\s+reminder\b",
    r"\badd\s+(?:another|one more)\b",
    r"\balso\s+remind me\b",
    r"\bremind me\s+also\b",
)


def is_new_reminder_request(message):
    """Detect an explicit request to start an additional reminder."""
    text = _normalise(message)
    return bool(text and any(re.search(pattern, text) for pattern in NEW_REMINDER_PATTERNS))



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


def explicit_time_count(message):
    """Count user-supplied clock times/durations to prevent inferred batch times."""
    text = _normalise(message)
    clock_times = re.findall(
        r"\b(?:at\s*)?(?:1[0-2]|0?[1-9])(?::[0-5]\d)?\s*(?:a\.?m\.?|p\.?m\.?)\b",
        text,
    )
    twenty_four_hour_times = re.findall(r"\b(?:[01]?\d|2[0-3]):[0-5]\d\b", text)
    named_times = re.findall(r"\b(noon|midnight)\b", text)
    relative_durations = re.findall(r"\bin\s+\d+\s+(?:minutes?|hours?)\b", text)
    return len(clock_times) + len(twenty_four_hour_times) + len(named_times) + len(relative_durations)


def has_explicit_time(message):
    """Return True only when the user supplied a clock time or clear duration."""
    return explicit_time_count(message) > 0


CONFIRM_PATTERNS = (
    r"yes",
    r"yes please",
    r"confirm",
    r"confirm and save",
    r"save it",
    r"go ahead",
    r"looks good",
    r"that's correct",
    r"that is correct",
)

CANCEL_PATTERNS = (
    r"no",
    r"no thanks",
    r"cancel",
    r"cancel it",
    r"discard",
    r"discard it",
    r"stop",
)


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


def conversation_decision(message, pending_draft=None, pending_drafts=None):
    """Choose the next safe conversation step; never writes to the database."""
    drafts = pending_drafts if isinstance(pending_drafts, list) else None
    if drafts is None and pending_draft:
        drafts = [pending_draft]
    if drafts:
        confirmation = detect_confirmation(message)
        if confirmation == "confirm":
            return {"decision": "confirm_pending", "drafts": drafts}
        if confirmation == "cancel":
            return {"decision": "cancel_pending", "drafts": []}
        return {
            "decision": "refine_pending",
            "drafts": drafts,
            "needs_clarification": any(missing_draft_fields(item) for item in drafts),
        }

    intent = detect_intent(message)
    if intent == "create":
        return {"decision": "prepare_draft", "drafts": []}
    if intent == "list":
        return {"decision": "list_reminders", "drafts": []}
    return {"decision": "clarify_intent", "drafts": []}
