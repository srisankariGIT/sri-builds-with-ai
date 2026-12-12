from decimal import Decimal

from django.contrib.auth import get_user_model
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
        self.assertEqual(response.status_code, 401)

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
