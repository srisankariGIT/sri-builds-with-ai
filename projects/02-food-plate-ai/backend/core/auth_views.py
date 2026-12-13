import json
import logging

from django.contrib.auth import authenticate, get_user_model, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

logger = logging.getLogger(__name__)


def _body(request):
    try:
        data = json.loads(request.body or "{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _user_data(user):
    return {"id": user.pk, "username": user.get_username(), "email": user.email}


@require_GET
@ensure_csrf_cookie
def csrf_token(request):
    return JsonResponse({"csrfToken": get_token(request)})


@require_POST
@csrf_protect
def register(request):
    data = _body(request)
    if data is None:
        return JsonResponse({"detail": "A valid JSON object is required."}, status=400)
    username = str(data.get("username", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password", "")
    if not username or len(username) > 150:
        return JsonResponse({"username": "Enter a username up to 150 characters."}, status=400)
    if not email or len(email) > 254 or "@" not in email:
        return JsonResponse({"email": "Enter a valid email address."}, status=400)
    if not isinstance(password, str):
        return JsonResponse({"password": "Enter a valid password."}, status=400)
    User = get_user_model()
    if User.objects.filter(username__iexact=username).exists():
        return JsonResponse({"username": "This username is already in use."}, status=400)
    if User.objects.filter(email__iexact=email).exists():
        return JsonResponse({"email": "This email is already in use."}, status=400)
    candidate = User(username=username, email=email)
    try:
        validate_password(password, user=candidate)
    except DjangoValidationError as exc:
        return JsonResponse({"password": list(exc.messages)}, status=400)
    try:
        user = User.objects.create_user(username=username, email=email, password=password)
        login(request, user)
    except Exception:
        # Log the server-side traceback without recording passwords or request bodies.
        logger.exception("Food Plate AI account registration failed")
        return JsonResponse(
            {"detail": "We couldn't create your account right now. Please try again shortly."},
            status=500,
        )
    return JsonResponse({"user": _user_data(user)}, status=201)


@require_POST
@csrf_protect
def session_login(request):
    data = _body(request)
    if data is None:
        return JsonResponse({"detail": "A valid JSON object is required."}, status=400)
    username = str(data.get("username", "")).strip()
    password = data.get("password", "")
    if not username or not isinstance(password, str) or not password:
        return JsonResponse({"detail": "Enter your username and password."}, status=400)
    user = authenticate(request, username=username, password=password)
    if user is None:
        return JsonResponse({"detail": "Invalid username or password."}, status=400)
    login(request, user)
    return JsonResponse({"user": _user_data(user)})


@require_POST
@csrf_protect
def session_logout(request):
    logout(request)
    return JsonResponse({"detail": "You are signed out."})


@require_GET
def current_user(request):
    return JsonResponse({"user": _user_data(request.user) if request.user.is_authenticated else None})
