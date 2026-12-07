from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from rest_framework import status
from unittest.mock import patch

User = get_user_model()

class AccountApiTests(APITestCase):
    def test_register_creates_user_with_hashed_password(self):
        response = self.client.post("/api/auth/register/", {
            "username": "sri-test", "email": "sri@example.com",
            "first_name": "Sri", "password": "StrongPass!234",
            "password_confirm": "StrongPass!234",
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = User.objects.get(username="sri-test")
        self.assertTrue(user.check_password("StrongPass!234"))

    def test_register_rejects_mismatched_passwords(self):
        response = self.client.post("/api/auth/register/", {
            "username": "another", "email": "another@example.com",
            "password": "StrongPass!234", "password_confirm": "DifferentPass!234",
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_and_current_user(self):
        User.objects.create_user(username="login-user", email="login@example.com", password="StrongPass!234")
        token = self.client.post("/api/auth/token/", {
            "username": "login-user", "password": "StrongPass!234"
        }, format="json")
        self.assertEqual(token.status_code, status.HTTP_200_OK)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token.data['access']}")
        me = self.client.get("/api/auth/me/")
        self.assertEqual(me.status_code, status.HTTP_200_OK)
        self.assertEqual(me.data["username"], "login-user")


class GoogleLoginApiTests(APITestCase):
    @patch("accounts.views.id_token.verify_oauth2_token")
    def test_google_login_creates_user_and_returns_jwt(self, verify_token):
        verify_token.return_value = {"email": "google@example.com", "email_verified": True, "given_name": "Google"}
        with self.settings(GOOGLE_CLIENT_ID="test-google-client-id"):
            response = self.client.post("/api/auth/google/", {"credential": "valid-token"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertTrue(User.objects.filter(email="google@example.com").exists())

    @patch("accounts.views.id_token.verify_oauth2_token")
    def test_google_login_reuses_existing_account(self, verify_token):
        existing = User.objects.create_user(username="existing-google", email="google@example.com", password="StrongPass!234")
        verify_token.return_value = {"email": "GOOGLE@example.com", "email_verified": True, "given_name": "Google"}
        with self.settings(GOOGLE_CLIENT_ID="test-google-client-id"):
            response = self.client.post("/api/auth/google/", {"credential": "valid-token"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["user"]["id"], existing.id)
        self.assertEqual(User.objects.filter(email__iexact="google@example.com").count(), 1)

    def test_google_login_requires_configuration(self):
        response = self.client.post("/api/auth/google/", {"credential": "token"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
