import json
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import Mock
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from .models import FoodItem, Meal
from .management.commands.fetch_food_catalogue_gemini import (
    DEFAULT_FOODS,
    _build_prompt,
    _generate_content_with_retries,
    _parse_draft_rows,
)


class HealthCheckTests(TestCase):
    def test_health_endpoint_reports_api_and_database_status(self):
        response = self.client.get(reverse("health-check"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")
        self.assertEqual(response.json()["service"], "Food Plate AI API")
        self.assertEqual(response.json()["database"], "connected")

    def test_health_endpoint_rejects_post_requests(self):
        response = self.client.post(reverse("health-check"))
        self.assertEqual(response.status_code, 405)


class FoodAndMealApiTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username="tester", password="safe-test-password")
        self.food = FoodItem.objects.create(
            name="Test cooked rice", category="grain",
            calories_kcal_per_100g=Decimal("130.00"),
            protein_g_per_100g=Decimal("2.70"),
            carbohydrates_g_per_100g=Decimal("28.00"),
            fat_g_per_100g=Decimal("0.30"),
            fibre_g_per_100g=Decimal("0.40"),
            source_name="Test reference", is_verified=True,
        )
        self.client = APIClient()

    def test_food_search_returns_only_verified_foods(self):
        FoodItem.objects.create(
            name="Unverified sample", calories_kcal_per_100g=0,
            protein_g_per_100g=0, carbohydrates_g_per_100g=0,
            fat_g_per_100g=0, fibre_g_per_100g=0,
            source_name="Pending review", is_verified=False,
        )
        response = self.client.get(reverse("food-list"), {"search": "rice"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["name"], "Test cooked rice")

    def test_meal_creation_requires_authentication(self):
        response = self.client.post(reverse("meal-list-create"), {
            "meal_type": "lunch",
            "items": [{"food_id": str(self.food.id), "portion_grams": "150.00"}],
        }, format="json")
        self.assertEqual(response.status_code, 403)

    def test_meal_creation_calculates_nutrients_server_side(self):
        self.client.force_authenticate(self.user)
        response = self.client.post(reverse("meal-list-create"), {
            "meal_type": "lunch",
            "items": [{"food_id": str(self.food.id), "portion_grams": "150.00"}],
        }, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["totals"]["calories_kcal"], Decimal("195.00"))
        self.assertEqual(response.data["totals"]["protein_g"], Decimal("4.05"))
        self.assertEqual(Meal.objects.filter(owner=self.user).count(), 1)

    def test_users_only_see_their_own_meals(self):
        self.client.force_authenticate(self.user)
        self.client.post(reverse("meal-list-create"), {
            "meal_type": "breakfast",
            "items": [{"food_id": str(self.food.id), "portion_grams": "100.00"}],
        }, format="json")
        other_user = get_user_model().objects.create_user(username="other", password="safe-test-password")
        self.client.force_authenticate(other_user)
        response = self.client.get(reverse("meal-list-create"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 0)


class FoodCatalogueImportTests(TestCase):
    def test_import_command_preserves_regional_names_for_search(self):
        csv_content = (
            "name,category,preparation,calories_kcal_per_100g,protein_g_per_100g,"
            "carbohydrates_g_per_100g,fat_g_per_100g,fibre_g_per_100g,"
            "source_name,source_reference,is_verified,regional_names\n"
            'Cooked rice,grain,cooked,130,2.7,28,0.3,0.4,Test source,https://example.org/data,true,"[""soru"", ""annam""]"\n'
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "foods.csv"
            path.write_text(csv_content, encoding="utf-8")
            call_command("import_food_catalogue", str(path))
        food = FoodItem.objects.get(name="Cooked rice")
        self.assertEqual(food.regional_names, ["soru", "annam"])
        response = self.client.get(reverse("food-list"), {"search": "annam"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]["name"], "Cooked rice")

    def test_import_command_rejects_invalid_regional_names_json(self):
        csv_content = (
            "name,category,preparation,calories_kcal_per_100g,protein_g_per_100g,"
            "carbohydrates_g_per_100g,fat_g_per_100g,fibre_g_per_100g,"
            "source_name,source_reference,is_verified,regional_names\n"
            'Cooked rice,grain,cooked,130,2.7,28,0.3,0.4,Test source,,true,"not-json"\n'
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "foods.csv"
            path.write_text(csv_content, encoding="utf-8")
            with self.assertRaises(Exception):
                call_command("import_food_catalogue", str(path))

    def test_import_command_supports_dry_run_and_verified_import(self):
        csv_content = (
            "name,category,preparation,calories_kcal_per_100g,protein_g_per_100g,"
            "carbohydrates_g_per_100g,fat_g_per_100g,fibre_g_per_100g,"
            "source_name,source_reference,is_verified\n"
            "Test millet,grain,raw,360,11,72,4,9,Test source,https://example.org/data,false\n"
        )
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "foods.csv"
            path.write_text(csv_content, encoding="utf-8")
            call_command("import_food_catalogue", str(path), dry_run=True)
            self.assertFalse(FoodItem.objects.filter(name="Test millet").exists())
            call_command("import_food_catalogue", str(path))
        food = FoodItem.objects.get(name="Test millet")
        self.assertFalse(food.is_verified)
        self.assertEqual(food.source_name, "Test source")
        self.assertEqual(food.protein_g_per_100g, Decimal("11"))

class SessionAuthenticationTests(TestCase):
    def setUp(self):
        self.client = APIClient(enforce_csrf_checks=True)
        self.csrf_url = reverse("auth-csrf")

    def _csrf_headers(self):
        response = self.client.get(self.csrf_url)
        self.assertEqual(response.status_code, 200)
        return {"HTTP_X_CSRFTOKEN": response.json()["csrfToken"]}

    def test_registration_requires_csrf_and_creates_authenticated_user(self):
        payload = {"username": "newmember", "email": "new@example.com", "password": "Strong-passphrase-2026!"}
        blocked = self.client.post(reverse("auth-register"), payload, format="json")
        self.assertEqual(blocked.status_code, 403)

        headers = self._csrf_headers()
        response = self.client.post(reverse("auth-register"), payload, format="json", **headers)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["user"]["username"], "newmember")
        self.assertEqual(self.client.get(reverse("auth-me")).json()["user"]["email"], "new@example.com")

    def test_login_and_logout_use_csrf_protected_session(self):
        user = get_user_model().objects.create_user(username="sessionuser", password="Strong-passphrase-2026!")
        headers = self._csrf_headers()
        response = self.client.post(
            reverse("auth-login"),
            {"username": "sessionuser", "password": "Strong-passphrase-2026!"},
            format="json",
            **headers,
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get(reverse("auth-me")).json()["user"]["id"], user.pk)

        # Django rotates the CSRF token on login; fetch the fresh token before logout.
        headers = self._csrf_headers()
        response = self.client.post(reverse("auth-logout"), {}, format="json", **headers)
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(self.client.get(reverse("auth-me")).json()["user"])

    def test_registration_rejects_weak_password(self):
        headers = self._csrf_headers()
        response = self.client.post(
            reverse("auth-register"),
            {"username": "weakmember", "email": "weak@example.com", "password": "123"},
            format="json",
            **headers,
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("password", response.json())



class GeminiFoodCatalogueDraftTests(TestCase):
    def test_default_catalogue_contains_the_agreed_30_foods(self):
        expected_names = {
            "Cooked white rice", "Idli", "Plain dosa", "Chapati", "Ven pongal",
            "Rava upma", "Cooked toor dal", "Cooked moong dal",
            "Cooked chickpeas", "Cooked rajma", "Cooked black chana",
            "Carrot", "Beetroot", "Potato", "Tomato", "Cucumber",
            "Spinach (Keerai)", "Cauliflower", "Banana", "Apple", "Papaya",
            "Orange", "Guava", "Plain curd", "Cow milk", "Boiled whole egg",
            "Paneer", "Cooked chicken breast", "Almonds", "Peanuts",
        }
        self.assertEqual(len(DEFAULT_FOODS), 30)
        self.assertEqual({name for name, _, _ in DEFAULT_FOODS}, expected_names)

    def setUp(self):
        self.requested = [
            ("Cooked rice", "grain", "boiled"),
            ("Idli", "grain", "steamed"),
        ]

    def test_prompt_requests_only_the_selected_foods_and_unverified_data(self):
        prompt = _build_prompt(self.requested)
        self.assertIn("Cooked rice", prompt)
        self.assertIn("Idli", prompt)
        self.assertIn("Do not add foods that were not requested", prompt)
        self.assertIn("NOT verified food-composition data", prompt)

    def test_parser_accepts_valid_requested_rows_as_unverified(self):
        response = {
            "foods": [
                {
                    "requested_name": "Cooked rice",
                    "status": "found",
                    "name": "Cooked rice",
                    "calories_kcal_per_100g": 130,
                    "protein_g_per_100g": 2.7,
                    "carbohydrates_g_per_100g": 28,
                    "fat_g_per_100g": 0.3,
                    "fibre_g_per_100g": 0.4,
                    "regional_names": ["soru", "annam", "soru"],
                }
            ]
        }
        rows = _parse_draft_rows(json.dumps(response), self.requested)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "Cooked rice")
        self.assertEqual(rows[0]["category"], "grain")
        self.assertEqual(rows[0]["is_verified"], "false")
        self.assertEqual(json.loads(rows[0]["regional_names"]), ["soru", "annam"])
        self.assertEqual(rows[0]["source_reference"], "")
        self.assertIn("no external source checked", rows[0]["source_evidence"])

    def test_parser_rejects_unrequested_duplicate_and_implausible_rows(self):
        response = {
            "foods": [
                {
                    "requested_name": "Cooked rice",
                    "status": "found",
                    "name": "Cooked rice",
                    "calories_kcal_per_100g": 130,
                    "protein_g_per_100g": 2.7,
                    "carbohydrates_g_per_100g": 28,
                    "fat_g_per_100g": 0.3,
                    "fibre_g_per_100g": 0.4,
                    "regional_names": [],
                },
                {
                    "requested_name": "Cooked rice",
                    "status": "found",
                    "name": "Duplicate rice",
                    "calories_kcal_per_100g": 130,
                    "protein_g_per_100g": 2.7,
                    "carbohydrates_g_per_100g": 28,
                    "fat_g_per_100g": 0.3,
                    "fibre_g_per_100g": 0.4,
                    "regional_names": [],
                },
                {
                    "requested_name": "Unrequested food",
                    "status": "found",
                    "name": "Unrequested food",
                    "calories_kcal_per_100g": 100,
                    "protein_g_per_100g": 5,
                    "carbohydrates_g_per_100g": 10,
                    "fat_g_per_100g": 2,
                    "fibre_g_per_100g": 1,
                    "regional_names": [],
                },
                {
                    "requested_name": "Idli",
                    "status": "found",
                    "name": "Idli",
                    "calories_kcal_per_100g": 150,
                    "protein_g_per_100g": 101,
                    "carbohydrates_g_per_100g": 28,
                    "fat_g_per_100g": 0.3,
                    "fibre_g_per_100g": 0.4,
                    "regional_names": [],
                },
            ]
        }
        rows = _parse_draft_rows(json.dumps(response), self.requested)
        self.assertEqual([row["name"] for row in rows], ["Cooked rice"])

    def test_parser_rejects_malformed_response_shape(self):
        with self.assertRaises(ValueError):
            _parse_draft_rows(json.dumps({"items": []}), self.requested)

    def test_retry_retries_transient_gemini_errors(self):
        class TemporaryGeminiError(Exception):
            code = 503

        client = Mock()
        client.models.generate_content.side_effect = [
            TemporaryGeminiError("service unavailable"),
            SimpleNamespace(text='{"foods": []}'),
        ]
        sleep = Mock()

        response = _generate_content_with_retries(
            client, "test-model", "test prompt", sleep=sleep
        )

        self.assertEqual(response.text, '{"foods": []}')
        self.assertEqual(client.models.generate_content.call_count, 2)
        sleep.assert_called_once_with(2)

    def test_retry_does_not_retry_non_transient_errors(self):
        class InvalidRequestError(Exception):
            code = 400

        client = Mock()
        client.models.generate_content.side_effect = InvalidRequestError("bad request")
        sleep = Mock()

        with self.assertRaises(InvalidRequestError):
            _generate_content_with_retries(
                client, "test-model", "test prompt", sleep=sleep
            )

        self.assertEqual(client.models.generate_content.call_count, 1)
        sleep.assert_not_called()
