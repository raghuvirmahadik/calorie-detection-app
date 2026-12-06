import unittest
from fastapi.testclient import TestClient
from calorie_app.api import app


class ApiTests(unittest.TestCase):
    def test_health_and_estimate(self):
        with TestClient(app) as client:      # 'with' runs the startup (creates the database)
            self.assertEqual(client.get("/health").json(), {"status": "ok"})
            r = client.post("/estimate", json={"meal": "2 roti, 1 bowl dal"})
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json()["totals"]["kcal"], 390.0)

    def test_empty_meal_is_rejected(self):
        with TestClient(app) as client:
            self.assertEqual(client.post("/estimate", json={"meal": ""}).status_code, 422)

    def test_oversized_meal_is_rejected(self):
        with TestClient(app) as client:
            self.assertEqual(client.post("/estimate", json={"meal": "roti " * 200}).status_code, 422)

    def test_foods_list(self):
        with TestClient(app) as client:
            self.assertGreater(len(client.get("/foods").json()), 30)


if __name__ == "__main__":
    unittest.main()
