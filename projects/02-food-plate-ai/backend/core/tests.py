import csv
from decimal import Decimal
import io
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import call_command, CommandError
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from .models import FoodItem, Meal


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
            "source_name,source_reference,is_verified,regional_names,source_record_id,dataset_name,dataset_version,license_name,license_url\n"
            'Cooked rice,grain,cooked,130,2.7,28,0.3,0.4,Test source,https://example.org/data,true,"[""soru"", ""annam""]",TEST-001,Test Dataset,1.0,CC0,https://creativecommons.org/publicdomain/zero/1.0/\n'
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



class FoodCatalogueImportValidationTests(TestCase):
    fieldnames = [
        "name", "category", "preparation", "calories_kcal_per_100g",
        "protein_g_per_100g", "carbohydrates_g_per_100g",
        "fat_g_per_100g", "fibre_g_per_100g", "source_name",
        "source_reference", "is_verified", "regional_names",
        "source_record_id", "dataset_name", "dataset_version",
        "license_name", "license_url", "source_retrieved_at",
        "permission_reference",
    ]

    def write_csv(self, **overrides):
        row = {
            "name": "Validation sample", "category": "other",
            "preparation": "raw", "calories_kcal_per_100g": "100",
            "protein_g_per_100g": "5", "carbohydrates_g_per_100g": "10",
            "fat_g_per_100g": "2", "fibre_g_per_100g": "1",
            "source_name": "Test source",
            "source_reference": "https://example.org/food",
            "is_verified": "false", "regional_names": "[]",
            "source_record_id": "", "dataset_name": "",
            "dataset_version": "", "license_name": "",
            "license_url": "", "source_retrieved_at": "",
            "permission_reference": "",
        }
        row.update(overrides)
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=self.fieldnames)
        writer.writeheader()
        writer.writerow(row)
        return output.getvalue()

    def run_import(self, content, *args):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "foods.csv"
            path.write_text(content, encoding="utf-8")
            call_command("import_food_catalogue", str(path), *args)

    def test_verified_food_without_provenance_is_rejected(self):
        with self.assertRaisesMessage(CommandError, "verified foods require provenance fields"):
            self.run_import(self.write_csv(is_verified="true"))
        self.assertFalse(FoodItem.objects.filter(name="Validation sample").exists())

    def test_verified_food_with_required_provenance_is_accepted(self):
        self.run_import(self.write_csv(
            is_verified="true", source_record_id="SRC-001",
            dataset_name="Test Dataset", dataset_version="1.0",
            license_name="CC0",
            license_url="https://creativecommons.org/publicdomain/zero/1.0/",
        ))
        food = FoodItem.objects.get(name="Validation sample")
        self.assertTrue(food.is_verified)
        self.assertEqual(food.source_record_id, "SRC-001")

    def test_negative_nutrient_value_is_rejected(self):
        with self.assertRaisesMessage(CommandError, "must be finite and non-negative"):
            self.run_import(self.write_csv(protein_g_per_100g="-1"))
        self.assertFalse(FoodItem.objects.filter(name="Validation sample").exists())

    def test_invalid_retrieval_date_is_rejected(self):
        with self.assertRaisesMessage(CommandError, "source_retrieved_at must use YYYY-MM-DD"):
            self.run_import(self.write_csv(source_retrieved_at="17-12-2026"))
        self.assertFalse(FoodItem.objects.filter(name="Validation sample").exists())

    def test_duplicate_food_is_skipped_without_update_flag(self):
        self.run_import(self.write_csv())
        self.run_import(self.write_csv(protein_g_per_100g="99"))
        food = FoodItem.objects.get(name="Validation sample")
        self.assertEqual(FoodItem.objects.filter(name="Validation sample").count(), 1)
        self.assertEqual(food.protein_g_per_100g, Decimal("5"))


class FoodCatalogueAdminTests(TestCase):
    def setUp(self):
        self.admin_user = get_user_model().objects.create_superuser(
            username="catalogueadmin", email="admin@example.com", password="Strong-admin-password-2026!"
        )
        self.import_url = reverse("admin:core_fooditem_import_csv")

    def test_food_catalogue_admin_has_csv_import_option(self):
        self.client.force_login(self.admin_user)
        response = self.client.get(reverse("admin:core_fooditem_changelist"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Import / update foods by CSV")

    def test_csv_import_creates_unverified_food_for_review(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.client.force_login(self.admin_user)
        content = (
            "name,category,preparation,calories_kcal_per_100g,protein_g_per_100g,"
            "carbohydrates_g_per_100g,fat_g_per_100g,fibre_g_per_100g,"
            "source_name,source_reference,is_verified,regional_names\\n"
            "Sample lentils,pulse,boiled,116,9,20,0.4,7.9,Pending source,,false,[]\\n"
        )
        upload = SimpleUploadedFile("foods.csv", content.encode("utf-8"), content_type="text/csv")
        response = self.client.post(self.import_url, {"csv_file": upload})
        self.assertEqual(response.status_code, 302)
        food = FoodItem.objects.get(name="Sample lentils")
        self.assertFalse(food.is_verified)

    def test_non_admin_cannot_open_csv_import(self):
        response = self.client.get(self.import_url)
        self.assertEqual(response.status_code, 302)
        self.assertIn("/admin/login/", response.url)

    def test_invalid_csv_does_not_partially_import_records(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        self.client.force_login(self.admin_user)
        content = (
            "name,category,preparation,calories_kcal_per_100g,protein_g_per_100g,"
            "carbohydrates_g_per_100g,fat_g_per_100g,fibre_g_per_100g,"
            "source_name,source_reference,is_verified\\n"
            "Valid first,grain,cooked,100,2,20,1,2,Test source,,false\\n"
            "Invalid second,unknown,cooked,100,2,20,1,2,Test source,,false\\n"
        )
        upload = SimpleUploadedFile("foods.csv", content.encode("utf-8"), content_type="text/csv")
        response = self.client.post(self.import_url, {"csv_file": upload})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(FoodItem.objects.filter(name="Valid first").exists())
        self.assertFalse(FoodItem.objects.filter(name="Invalid second").exists())
