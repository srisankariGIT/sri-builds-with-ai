import os
import secrets

from django.contrib.auth import get_user_model
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from .serializers import RegisterSerializer

User = get_user_model()


class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [permissions.AllowAny]


class GoogleLoginView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        credential = request.data.get("credential")
        client_id = os.getenv("GOOGLE_CLIENT_ID", "").strip()
        if not client_id:
            return Response(
                {"detail": "Google sign-in is not configured on the server yet."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        if not credential:
            return Response(
                {"detail": "Google did not provide a sign-in credential."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            identity = id_token.verify_oauth2_token(
                credential, GoogleRequest(), audience=client_id
            )
        except Exception:
            return Response(
                {"detail": "Google sign-in could not be verified. Please try again."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        email = (identity.get("email") or "").strip().lower()
        email_verified = identity.get("email_verified") in (True, "true", "True")
        if not email or not email_verified:
            return Response(
                {"detail": "Please use a Google account with a verified email address."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user = User.objects.filter(email__iexact=email).first()
        if user is None:
            base_username = (email.split("@", 1)[0] or "google_user")[:140]
            username = base_username
            while User.objects.filter(username__iexact=username).exists():
                username = f"{base_username[:130]}_{secrets.token_hex(4)}"
            user = User.objects.create_user(
                username=username,
                email=email,
                first_name=(identity.get("given_name") or identity.get("name") or "")[:150],
            )
        elif not user.is_active:
            return Response(
                {"detail": "This account is currently disabled. Please contact support."},
                status=status.HTTP_403_FORBIDDEN,
            )

        refresh = RefreshToken.for_user(user)
        return Response({
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "user": {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "first_name": user.first_name,
            },
        })


class CurrentUserView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        user = request.user
        return Response({
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "first_name": user.first_name,
        })
