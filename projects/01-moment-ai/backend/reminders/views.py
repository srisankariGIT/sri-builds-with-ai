import json
import logging
import os
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import filters, generics, status
from rest_framework.permissions import IsAuthenticated
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.response import Response
from rest_framework.views import APIView

from .agent_engine import conversation_decision, has_explicit_time, is_new_reminder_request, merge_draft
from .models import Reminder
from .serializers import ReminderSerializer

logger = logging.getLogger(__name__)


class ReminderListCreateView(generics.ListCreateAPIView):
    serializer_class = ReminderSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["title", "description", "category"]
    ordering_fields = ["remind_at", "created_at", "title"]

    def get_queryset(self):
        queryset = Reminder.objects.filter(user=self.request.user)
        category = self.request.query_params.get("category")
        completed = self.request.query_params.get("is_completed")
        if category:
            queryset = queryset.filter(category__iexact=category)
        if completed in ("true", "false"):
            queryset = queryset.filter(is_completed=(completed == "true"))
        return queryset

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ReminderDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ReminderSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Reminder.objects.filter(user=self.request.user)


class ConfirmReminderDraftsView(APIView):
    """Atomically save a user-confirmed batch of reminder drafts."""
    permission_classes = [IsAuthenticated]

    def post(self, request):
        drafts = request.data.get("drafts")
        if not isinstance(drafts, list) or not drafts or len(drafts) > 10:
            return Response(
                {"error": "Submit between 1 and 10 reminder drafts."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        allowed_categories = {choice[0] for choice in Reminder.CATEGORIES}
        normalised = []
        for index, item in enumerate(drafts):
            if not isinstance(item, dict):
                return Response(
                    {"error": f"Reminder {index + 1} is invalid."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            category = item.get("category") or "Personal"
            if category not in allowed_categories:
                category = "Personal"
            remind_at_raw = item.get("remind_at")
            remind_at = parse_datetime(remind_at_raw) if isinstance(remind_at_raw, str) else None
            if remind_at is None:
                return Response(
                    {"error": f"Reminder {index + 1} needs a valid date and time."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            if timezone.is_naive(remind_at):
                remind_at = timezone.make_aware(remind_at, timezone.get_current_timezone())
            normalised.append({
                "title": str(item.get("title") or "").strip()[:255],
                "description": str(item.get("description") or "")[:2000],
                "category": category,
                "remind_at": remind_at,
            })

        serializer = ReminderSerializer(data=normalised, many=True)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            saved = [
                Reminder.objects.create(user=request.user, **validated)
                for validated in serializer.validated_data
            ]
        return Response(
            ReminderSerializer(saved, many=True).data,
            status=status.HTTP_201_CREATED,
        )


class ParseReminderView(APIView):
    """Use Gemini to prepare one reminder draft; never save it automatically."""
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "ai_parse"

    def post(self, request):
        text = request.data.get("text", "")
        if not isinstance(text, str) or not text.strip():
            return Response({"error": "Enter what you want to remember."}, status=status.HTTP_400_BAD_REQUEST)
        if len(text) > 1000:
            return Response({"error": "Please keep the request under 1,000 characters."}, status=status.HTTP_400_BAD_REQUEST)

        api_key = os.getenv("GEMINI_API_KEY")
        model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip()
        if not api_key:
            return Response(
                {"error": "AI drafting is not configured yet. You can still create a reminder using the form."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        now = timezone.localtime().isoformat()
        prompt = (
            "You prepare exactly one family reminder draft from the user's request. "
            "The current local date and time is " + now + " in Asia/Kolkata. "
            "Return a JSON object with these keys: title, description, category, remind_at, "
            "needs_clarification, clarification_question. category must be one of Family, Kids, "
            "Work, Health, Personal, Other. remind_at must be an ISO 8601 datetime with timezone "
            "offset, or null. If there is not enough information to identify a clear future reminder "
            "date and time, set needs_clarification to true and ask one short question. Do not invent "
            "a date or time. If the date or time is ambiguous, ask for clarification. If the time is "
            "in the past, ask for a future date and time. Never claim that the reminder was saved. "
            "If the user asks for multiple distinct reminders in one message, do not choose one yourself and do not silently drop any. Ask which reminder they want to create first, and keep draft null until they choose. Handle only that one reminder in the current request. "
            "User request: " + text.strip()
        )
        payload = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }
        outbound = Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            data=json.dumps(payload).encode("utf-8"),
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(outbound, timeout=25) as response:
                result = json.loads(response.read().decode("utf-8"))
            parts = result["candidates"][0]["content"]["parts"]
            content = next(part["text"] for part in parts if isinstance(part.get("text"), str))
            draft = json.loads(content)
        except HTTPError as exc:
            # Log Google's response details for debugging, but never log the API key.
            try:
                error_body = exc.read().decode("utf-8", errors="replace")[:1000]
            except Exception:
                error_body = "No response body"
            logger.error("Gemini API returned HTTP %s: %s", exc.code, error_body)
            return Response(
                {"error": "I couldn't prepare that reminder right now. Please try again or use the form."},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except (URLError, TimeoutError) as exc:
            logger.error("Gemini API connection failed: %s", getattr(exc, "reason", str(exc)))
            return Response(
                {"error": "I couldn't prepare that reminder right now. Please try again or use the form."},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except (KeyError, IndexError, StopIteration, ValueError, json.JSONDecodeError) as exc:
            logger.exception("Gemini response could not be parsed: %s", exc)
            return Response(
                {"error": "I couldn't prepare that reminder right now. Please try again or use the form."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        # Do not let the model invent a default time for vague phrases such as
        # "tomorrow morning". The user must provide a clock time or duration.
        if not has_explicit_time(text):
            return Response({
                "needs_clarification": True,
                "question": "What time should I set for this reminder?",
            })

        title = str(draft.get("title") or "").strip()
        category = draft.get("category") or "Personal"
        remind_at_raw = draft.get("remind_at")
        remind_at = parse_datetime(remind_at_raw) if isinstance(remind_at_raw, str) else None
        if remind_at and timezone.is_naive(remind_at):
            remind_at = timezone.make_aware(remind_at, timezone.get_current_timezone())

        if draft.get("needs_clarification") or not title or not remind_at:
            return Response({
                "needs_clarification": True,
                "question": str(draft.get("clarification_question") or "What date and time should I remind you?")[:300],
            })

        if remind_at <= timezone.now():
            return Response({
                "needs_clarification": True,
                "question": "That time has already passed. What future date and time should I use?",
            })

        allowed_categories = {choice[0] for choice in Reminder.CATEGORIES}
        if category not in allowed_categories:
            category = "Personal"

        return Response({
            "needs_clarification": False,
            "draft": {
                "title": title[:255],
                "description": str(draft.get("description") or "")[:2000],
                "category": category,
                "remind_at": remind_at.isoformat(),
            },
            "requires_confirmation": True,
        })



class ChatReminderView(APIView):
    """Handle one turn in a reminder-focused chat; return drafts but never save them."""
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "ai_parse"

    def post(self, request):
        message = request.data.get("message", "")
        history = request.data.get("history", [])
        last_saved_reminder_id = request.data.get("last_saved_reminder_id")
        pending_draft = request.data.get("pending_draft")
        if not isinstance(pending_draft, dict):
            pending_draft = None
        else:
            pending_draft = {
                "title": str(pending_draft.get("title") or "")[:255],
                "description": str(pending_draft.get("description") or "")[:2000],
                "category": str(pending_draft.get("category") or "Personal")[:50],
                "remind_at": str(pending_draft.get("remind_at") or "")[:100],
            }
            if not pending_draft["title"] or not pending_draft["remind_at"]:
                pending_draft = None

        if not isinstance(message, str) or not message.strip():
            return Response({"error": "Type a message to continue."}, status=status.HTTP_400_BAD_REQUEST)
        if len(message) > 1000:
            return Response({"error": "Please keep each message under 1,000 characters."}, status=status.HTTP_400_BAD_REQUEST)
        if not isinstance(history, list) or len(history) > 12:
            return Response({"error": "This chat is too long. Please start a new conversation."}, status=status.HTTP_400_BAD_REQUEST)

        safe_history = []
        for turn in history:
            if not isinstance(turn, dict) or turn.get("role") not in ("user", "model"):
                return Response({"error": "The chat history is invalid. Please start a new conversation."}, status=status.HTTP_400_BAD_REQUEST)
            content = turn.get("content")
            if not isinstance(content, str) or not content.strip() or len(content) > 1000:
                return Response({"error": "A chat message is invalid. Please start a new conversation."}, status=status.HTTP_400_BAD_REQUEST)
            safe_history.append({"role": turn["role"], "parts": [{"text": content}]})

        # Do not let a request for another reminder overwrite an unfinished draft.
        # The user must confirm or cancel the current draft before starting the next one.
        if pending_draft and is_new_reminder_request(message):
            return Response({
                "message": (
                    "I have an unfinished reminder draft. Please confirm & save it or "
                    "cancel it before we start another reminder. Your current draft is unchanged."
                ),
                "draft": pending_draft,
                "requires_confirmation": True,
                "action": "finish_pending_first",
                "target_reminder_id": None,
            })

        # Route clear intents and explicit draft decisions before calling Gemini.
        decision = conversation_decision(message, pending_draft)
        if decision["decision"] == "confirm_pending":
            return Response({
                "message": "Your reminder draft is ready. Please select Confirm & save below when you are happy with the details.",
                "draft": pending_draft,
                "requires_confirmation": True,
                "action": "confirm_pending",
                "target_reminder_id": None,
            })
        if decision["decision"] == "cancel_pending":
            return Response({
                "message": "No problem. I've discarded this draft. Nothing was saved.",
                "draft": None,
                "requires_confirmation": False,
                "action": "cancel",
                "target_reminder_id": None,
            })
        if decision["decision"] == "list_reminders":
            upcoming = Reminder.objects.filter(user=request.user, is_completed=False).order_by("remind_at")[:5]
            if not upcoming:
                summary = "You don't have any upcoming reminders yet."
            else:
                lines = [
                    f"• {item.title} — {timezone.localtime(item.remind_at).strftime('%d %b, %I:%M %p')}"
                    for item in upcoming
                ]
                summary = "Here are your next reminders:\n" + "\n".join(lines)
            return Response({
                "message": summary,
                "draft": None,
                "requires_confirmation": False,
                "action": "list",
                "target_reminder_id": None,
            })
        if decision["decision"] == "clarify_intent":
            return Response({
                "message": "I can help create a reminder or show your upcoming reminders. What would you like to do?",
                "draft": None,
                "requires_confirmation": False,
                "action": "clarify",
                "target_reminder_id": None,
            })

        api_key = os.getenv("GEMINI_API_KEY")
        model = os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip()
        if not api_key:
            return Response(
                {"error": "AI chat is not configured yet. You can still create a reminder using the form."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        last_saved_reminder = None
        is_correction = False
        if last_saved_reminder_id is not None:
            try:
                last_saved_reminder = Reminder.objects.filter(user=request.user, id=int(last_saved_reminder_id)).first()
            except (TypeError, ValueError):
                last_saved_reminder = None
            correction_pattern = r"\b(actually|change|update| 수정|move|make it|instead|reschedule|shift|correct|change it|move it)\b"
            is_correction = bool(last_saved_reminder and re.search(correction_pattern, message, re.IGNORECASE))

        now = timezone.localtime().isoformat()
        system_instruction = (
            "You are MOMent AI, a warm, concise personal and family reminder assistant. "
            "Your main task is to help the signed-in user prepare exactly one reminder through conversation. "
            "Current local date and time: " + now + " (Asia/Kolkata). "
            "Ask only one short follow-up question when an essential detail is missing. "
            "Do not invent dates or times. Resolve relative dates using the supplied current local time. "
            "A reminder needs a clear title and a future date and time. "
            "Allowed categories: Family, Kids, Work, Health, Personal, Other. "
            "Return ONLY a JSON object with keys: reply, draft. "
            "reply is the short natural-language response to show in chat. "
            "draft is null until all required details are clear. Once complete, draft must be an object "
            "with title, description, category, remind_at. remind_at must be ISO 8601 with timezone offset. "
            "If the user changes a detail, update the draft accordingly. "
            "When the CURRENT SAVED REMINDER context is provided and the latest message clearly asks to change it, "
            "return a complete revised draft for that same reminder, not a new reminder. Preserve every detail "
            "that the user did not ask to change. "
            "If the user asks for multiple distinct reminders in one message, do not choose one yourself and do not silently drop any. Ask which reminder they want to create first, and return draft as null until they choose. Handle only that one reminder in the current request. "
            "Never claim a reminder is saved or scheduled. The app will show the draft for user review "
            "and will save it only after the user explicitly confirms."
        )
        if is_correction:
            system_instruction += (
                "\\nCURRENT SAVED REMINDER TO EDIT (the user owns this reminder): "
                + json.dumps({
                    "title": last_saved_reminder.title,
                    "description": last_saved_reminder.description,
                    "category": last_saved_reminder.category,
                    "remind_at": last_saved_reminder.remind_at.isoformat(),
                })
                + "\\nThis is an edit to that reminder. Return its complete updated details as draft."
            )
        elif pending_draft:
            system_instruction += (
                "\\nCURRENT UNSAVED DRAFT: " + json.dumps(pending_draft)
                + "\\nThe user is refining this unsaved draft. Apply the latest requested change "
                "to these details and return the complete revised draft. Do not create a second reminder."
            )
        contents = safe_history + [{"role": "user", "parts": [{"text": message.strip()}]}]
        payload = {
            "systemInstruction": {"parts": [{"text": system_instruction}]},
            "contents": contents,
            "generationConfig": {
                "temperature": 0.2,
                "responseMimeType": "application/json",
            },
        }
        outbound = Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            data=json.dumps(payload).encode("utf-8"),
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(outbound, timeout=25) as response:
                result = json.loads(response.read().decode("utf-8"))
            parts = result["candidates"][0]["content"]["parts"]
            content = next(part["text"] for part in parts if isinstance(part.get("text"), str))
            answer = json.loads(content)
        except HTTPError as exc:
            try:
                error_body = exc.read().decode("utf-8", errors="replace")[:1000]
            except Exception:
                error_body = "No response body"
            logger.error("Gemini chat API returned HTTP %s: %s", exc.code, error_body)
            return Response(
                {"error": "I couldn't respond right now. Please try again in a moment."},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except (URLError, TimeoutError) as exc:
            logger.error("Gemini chat connection failed: %s", getattr(exc, "reason", str(exc)))
            return Response(
                {"error": "I couldn't connect right now. Please check your connection and try again."},
                status=status.HTTP_502_BAD_GATEWAY,
            )
        except (KeyError, IndexError, StopIteration, ValueError, TypeError) as exc:
            logger.exception("Gemini chat response could not be parsed: %s", exc)
            return Response(
                {"error": "I couldn't understand that response. Please try sending your message again."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        reply = str(answer.get("reply") or "I can help with that. What date and time should I use?").strip()[:1000]
        raw_draft = answer.get("draft")
        draft = None
        # Gemini can occasionally invent a convenient default such as 9:00 AM
        # for phrases like "tomorrow morning". Never show a confirmable draft
        # unless the user supplied a specific clock time or clear duration.
        if not pending_draft and not has_explicit_time(message):
            raw_draft = None
            if "what time" not in reply.lower():
                reply = "What time should I use for this reminder?"
        if isinstance(raw_draft, dict):
            # Preserve previously confirmed draft fields when Gemini returns a
            # partial update to a follow-up message.
            candidate = merge_draft(pending_draft, raw_draft) if pending_draft else raw_draft
            title = str(candidate.get("title") or "").strip()
            category = str(candidate.get("category") or "Personal").strip()
            remind_at_raw = candidate.get("remind_at")
            remind_at = parse_datetime(remind_at_raw) if isinstance(remind_at_raw, str) else None
            if remind_at and timezone.is_naive(remind_at):
                remind_at = timezone.make_aware(remind_at, timezone.get_current_timezone())

            if title and remind_at and remind_at > timezone.now():
                allowed_categories = {choice[0] for choice in Reminder.CATEGORIES}
                if category not in allowed_categories:
                    category = "Personal"
                draft = {
                    "title": title[:255],
                    "description": str(candidate.get("description") or "")[:2000],
                    "category": category,
                    "remind_at": remind_at.isoformat(),
                }
            else:
                reply = "I have the reminder details, but I still need a clear future date and time. When should I remind you?"
        return Response({
            "message": reply,
            "draft": draft,
            "requires_confirmation": bool(draft),
            "action": "update" if draft and is_correction else "create",
            "target_reminder_id": last_saved_reminder.id if draft and is_correction else None,
        })
