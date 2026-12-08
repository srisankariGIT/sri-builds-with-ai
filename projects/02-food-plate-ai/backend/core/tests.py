from django.test import TestCase
from django.urls import reverse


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
