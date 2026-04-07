import unittest

from fastapi.testclient import TestClient

from app.main import app


class ShipmentOrchestrationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_health_endpoint_lists_locations(self) -> None:
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["status"], "ok")
        self.assertTrue(any(location["name"] == "Dubai" for location in payload["supported_locations"]))

    def test_sample_route_returns_feasible_solution(self) -> None:
        response = self.client.post(
            "/orchestrate_shipment",
            json={
                "origin": "Dubai",
                "destination": "Rotterdam",
                "weight_kg": 500,
                "volume_cbm": 3,
                "max_delivery_days": 5,
                "max_cost_usd": 4000,
                "strategy": "balanced",
                "planning_date": "2026-04-07",
            },
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertTrue(payload["feasible"])
        self.assertLessEqual(payload["total_duration_days"], 5)
        self.assertLessEqual(payload["total_cost_usd"], 4000)
        self.assertGreaterEqual(len(payload["alternative_routes"]), 1)
        status_response = self.client.get(f"/shipments/{payload['shipment_id']}")
        self.assertEqual(status_response.status_code, 200)
        status_payload = status_response.json()
        self.assertEqual(status_payload["shipment_id"], payload["shipment_id"])
        self.assertEqual(status_payload["selected_option"]["route_id"], payload["selected_option"]["route_id"])
        history_response = self.client.get(f"/shipment/{payload['shipment_id']}/history")
        self.assertEqual(history_response.status_code, 200)
        history_payload = history_response.json()
        self.assertGreaterEqual(len(history_payload["decisions"]), 1)

    def test_alert_feed_endpoint_returns_list(self) -> None:
        response = self.client.get("/alerts")
        self.assertEqual(response.status_code, 200)
        self.assertIsInstance(response.json(), list)

    def test_tight_sla_surfaces_non_feasible_fallback(self) -> None:
        response = self.client.post(
            "/orchestrate_shipment",
            json={
                "origin": "Dubai",
                "destination": "Rotterdam",
                "weight_kg": 500,
                "volume_cbm": 3,
                "max_delivery_days": 1,
                "max_cost_usd": 2500,
                "strategy": "strict_sla",
                "planning_date": "2026-04-07",
            },
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertFalse(payload["feasible"])
        self.assertGreater(len(payload["rejected_routes"]), 0)
        self.assertIn("No route satisfied all hard constraints", payload["reasoning"])


if __name__ == "__main__":
    unittest.main()
