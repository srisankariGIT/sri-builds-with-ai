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

        # Prevent accidental duplicates regardless of category. A reminder is
        # considered a duplicate when its normalized title and exact scheduled
        # datetime already exist for this user, or repeat within this batch.
        def duplicate_key(title, remind_at):
            normalized_title = re.sub(r"[^a-z0-9]+", " ", title.casefold()).strip()
            return (normalized_title, remind_at)

        existing_keys = {
            duplicate_key(item["title"], item["remind_at"])
            for item in Reminder.objects.filter(user=request.user).values("title", "remind_at")
        }
        seen_keys = set()
        duplicate_titles = []
        for validated in serializer.validated_data:
            key = duplicate_key(validated["title"], validated["remind_at"])
            if key in existing_keys or key in seen_keys:
                duplicate_titles.append(validated["title"])
            seen_keys.add(key)
        if duplicate_titles:
            return Response(
                {
                    "error": "A matching reminder already exists. No reminders in this batch were saved.",
                    "duplicates": duplicate_titles,
                },
                status=status.HTTP_409_CONFLICT,
            )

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
            "If the user asks for multiple reminders, ask them to submit one reminder at a time for now. "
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
            "drafts is an empty array until all required details are clear. Once complete, drafts must be an array of objects, one per requested reminder "
            "each with title, description, category, remind_at. remind_at must be ISO 8601 with timezone offset. Include every reminder requested; never omit one silently. "
            "If the user changes a detail, update the draft accordingly. "
            "When the CURRENT SAVED REMINDER context is provided and the latest message clearly asks to change it, "
            "return a complete revised draft for that same reminder, not a new reminder. Preserve every detail "
            "that the user did not ask to change. "
            "If the user asks for multiple reminders, prepare all of them in drafts. If any requested reminder lacks an essential date or time, ask a clarification question and do not return a partial batch. "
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
        raw_drafts = answer.get("drafts")
        if raw_drafts is None and isinstance(answer.get("draft"), dict):
            raw_drafts = [answer["draft"]]
        if raw_drafts is None:
            raw_drafts = []
        if not isinstance(raw_drafts, list) or len(raw_drafts) > 10:
            return Response({"error": "I could not prepare that reminder batch. Please try again."}, status=status.HTTP_502_BAD_GATEWAY)
        drafts = []
        allowed_categories = {choice[0] for choice in Reminder.CATEGORIES}
        for raw_draft in raw_drafts:
            if not isinstance(raw_draft, dict):
                drafts = []
                reply = "I couldn't validate every reminder. Please clarify the missing details before saving."
                break
            title = str(raw_draft.get("title") or "").strip()
            category = str(raw_draft.get("category") or "Personal").strip()
            remind_at_raw = raw_draft.get("remind_at")
            remind_at = parse_datetime(remind_at_raw) if isinstance(remind_at_raw, str) else None
            if remind_at and timezone.is_naive(remind_at):
                remind_at = timezone.make_aware(remind_at, timezone.get_current_timezone())
            if not title or not remind_at or remind_at <= timezone.now():
                drafts = []
                reply = "At least one reminder needs a clear future date and time. Please clarify before saving the batch."
                break
            if category not in allowed_categories:
                category = "Personal"
            drafts.append({
                "title": title[:255],
                "description": str(raw_draft.get("description") or "")[:2000],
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
