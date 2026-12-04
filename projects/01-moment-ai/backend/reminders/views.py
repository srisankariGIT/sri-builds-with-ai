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

from .agent_engine import conversation_decision, explicit_time_count, has_explicit_time, is_new_reminder_request, merge_draft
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
        pending_drafts = request.data.get("pending_drafts")
        if not isinstance(pending_drafts, list):
            legacy_pending = request.data.get("pending_draft")
            pending_drafts = [legacy_pending] if isinstance(legacy_pending, dict) else []
        pending_drafts = [
            {
                "title": str(item.get("title") or "")[:255],
                "description": str(item.get("description") or "")[:2000],
                "category": str(item.get("category") or "Personal")[:50],
                "remind_at": str(item.get("remind_at") or "")[:100],
            }
            for item in pending_drafts[:10] if isinstance(item, dict)
        ]
        pending_drafts = [item for item in pending_drafts if item["title"] and item["remind_at"]]
        pending_draft = pending_drafts[0] if len(pending_drafts) == 1 else None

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

        # Do not replace unfinished drafts with a new request; finish the current batch first.
        if pending_drafts and is_new_reminder_request(message):
            return Response({
                "message": "I have pending reminder drafts. Please confirm and save them or cancel the batch before starting another request.",
                "drafts": pending_drafts,
                "draft": pending_drafts[0] if len(pending_drafts) == 1 else None,
                "requires_confirmation": True,
                "action": "finish_pending_first",
                "target_reminder_id": None,
            })

        # Route confirmation/cancellation for the entire pending batch before calling Gemini.
        decision = conversation_decision(message, pending_drafts=pending_drafts)
        if decision["decision"] == "confirm_pending":
            return Response({
                "message": f"I have {len(pending_drafts)} reminder draft(s) ready. Review them and select Confirm & save.",
                "drafts": pending_drafts,
                "draft": pending_drafts[0] if len(pending_drafts) == 1 else None,
                "requires_confirmation": True,
                "action": "confirm_pending",
                "target_reminder_id": None,
            })
        if decision["decision"] == "cancel_pending":
            return Response({
                "message": "No problem. I've discarded all pending drafts. Nothing was saved.",
                "drafts": [],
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
                "drafts": [],
                "draft": None,
                "requires_confirmation": False,
                "action": "list",
                "target_reminder_id": None,
            })
        if decision["decision"] == "clarify_intent":
            return Response({
                "message": "I can help create a reminder or show your upcoming reminders. What would you like to do?",
                "drafts": [],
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
            "Your task is to help the signed-in user prepare one or more reminders through conversation. "
            "Current local date and time: " + now + " (Asia/Kolkata). "
            "Ask only one short follow-up question when an essential detail is missing. "
            "Do not invent dates or times. Resolve relative dates using the supplied current local time. "
            "A reminder needs a clear title and a future date and time. "
            "Allowed categories: Family, Kids, Work, Health, Personal, Other. "
            "Return ONLY a JSON object with keys: reply, drafts. "
            "reply is the short natural-language response to show in chat. "
            "drafts is an array of reminder objects; return an empty array until the request is clear. "
            "Each item has title, description, category, remind_at. remind_at must be ISO 8601 with timezone offset. "
            "If the user changes a detail, update the draft accordingly. "
            "When the CURRENT SAVED REMINDER context is provided and the latest message clearly asks to change it, "
            "return a complete revised draft for that same reminder, not a new reminder. Preserve every detail "
            "that the user did not ask to change. "
            "For multiple reminders, include every distinct reminder in drafts; never silently drop any. "
            "If any item lacks a clear title, date, or explicit time, ask one concise clarification and return "
            "no confirmable drafts until all items are complete. Do not invent dates or times. "
            "Never claim a reminder is saved or scheduled. The app will show the drafts for user review "
            "and will save them only after the user explicitly confirms."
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
        elif pending_drafts:
            system_instruction += (
                "\\nCURRENT UNSAVED DRAFTS: " + json.dumps(pending_drafts)
                + "\\nThe user is refining this batch. Preserve all drafts and apply the requested change "
                "to the relevant item. Return the complete revised drafts array."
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
        raw_drafts = answer.get("drafts")
        if raw_drafts is None and isinstance(answer.get("draft"), dict):
            raw_drafts = [answer["draft"]]
        drafts = []

        # Do not accept model-invented default clock times for vague requests.
        if not pending_drafts and not has_explicit_time(message):
            raw_drafts = []
            if "what time" not in reply.lower():
                reply = "What time should I use for each reminder?"

        if isinstance(raw_drafts, list):
            candidates = raw_drafts[:10]
            if pending_drafts and len(candidates) != len(pending_drafts):
                candidates = []
                reply = "I couldn't safely match the update to every pending reminder. Please restate the full reminder list so I can preserve each item."
            if not pending_drafts and explicit_time_count(message) < len(candidates):
                candidates = []
                reply = "Please provide a specific time for each reminder so I don't guess any of them."
            if pending_drafts and len(candidates) == 1:
                candidates = [merge_draft(pending_drafts[0], candidates[0])]
            allowed_categories = {choice[0] for choice in Reminder.CATEGORIES}
            for candidate in candidates:
                if not isinstance(candidate, dict):
                    drafts = []
                    reply = "I couldn't validate every reminder. Please clarify the request."
                    break
                title = str(candidate.get("title") or "").strip()
                category = str(candidate.get("category") or "Personal").strip()
                raw_datetime = candidate.get("remind_at")
                remind_at = parse_datetime(raw_datetime) if isinstance(raw_datetime, str) else None
                if remind_at and timezone.is_naive(remind_at):
                    remind_at = timezone.make_aware(remind_at, timezone.get_current_timezone())
                if not title or not remind_at or remind_at <= timezone.now():
                    drafts = []
                    reply = "I need a clear title and future date and time for every reminder. Could you clarify the missing details?"
                    break
                if category not in allowed_categories:
                    category = "Personal"
                drafts.append({
                    "title": title[:255],
                    "description": str(candidate.get("description") or "")[:2000],
                    "category": category,
                    "remind_at": remind_at.isoformat(),
                })

        return Response({
            "message": reply,
            "drafts": drafts,
            "draft": drafts[0] if len(drafts) == 1 else None,
            "requires_confirmation": bool(drafts),
            "action": "update" if drafts and is_correction else "create",
            "target_reminder_id": last_saved_reminder.id if drafts and is_correction else None,
        })
