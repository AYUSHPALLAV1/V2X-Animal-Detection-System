"""Dashboard smoke test with no model or webcam. Run from a clean checkout."""
import os
import unittest

os.environ["V2X_VIDEO_SOURCE"] = ""
from fastapi.testclient import TestClient
from backend.main import app


class DashboardTest(unittest.TestCase):
    def test_offline(self):
        with TestClient(app) as client:
            for endpoint in ("/", "/analytics", "/api/system/status", "/openapi.json"):
                with self.subTest(endpoint=endpoint):
                    self.assertEqual(client.get(endpoint).status_code, 200)
            self.assertEqual(client.post("/api/video/source", params={"source": "invalid"}).status_code, 400)
