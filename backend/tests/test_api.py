import json
import os
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from leadchecker import server


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        server.DB_PATH = __import__("pathlib").Path(self.tmp.name) / "test.sqlite3"
        server.connect().close()
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.httpd.server_port}"

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=2)
        self.tmp.cleanup()

    def get(self, path):
        with urlopen(self.base + path) as response:
            return response.status, json.loads(response.read())

    def post(self, path, payload):
        body = json.dumps(payload).encode()
        request = Request(self.base + path, data=body, headers={"Content-Type": "application/json"})
        with urlopen(request) as response:
            return response.status, json.loads(response.read())

    def test_health_and_industries(self):
        self.assertTrue(self.get("/api/health")[1]["ok"])
        self.assertEqual(len(self.get("/api/industries")[1]["industries"]), 8)

    def test_create_and_list_lead_persists(self):
        status, created = self.post("/api/leads", {
            "industry": "gym", "full_name": "Test Member", "phone": "+919876543210",
            "need": "membership", "consent_status": "unknown"
        })
        self.assertEqual(status, 201)
        self.assertEqual(created["lead"]["score"], 35)
        listed = self.get("/api/leads?industry=gym")[1]["leads"]
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["name"], "Test Member")
        self.assertEqual(listed[0]["consent_status"], "unknown")

    def test_csv_import_and_analytics(self):
        status, result = self.post("/api/import", {
            "industry": "salon",
            "csv_text": "full_name,phone,source,need,consent_status\nAnaya,+919876543210,website,haircut,granted\n"
        })
        self.assertEqual(status, 200)
        self.assertEqual(result["imported"], 1)
        analytics = self.get("/api/analytics?industry=salon")[1]["analysis"]
        self.assertEqual(analytics["total_leads"], 1)
        self.assertEqual(analytics["consent_granted"], 1)

    def test_invalid_lead_is_rejected(self):
        request = Request(self.base + "/api/leads", data=b'{"industry":"gym","full_name":""}',
                          headers={"Content-Type": "application/json"})
        with self.assertRaises(HTTPError) as error:
            urlopen(request)
        self.assertEqual(error.exception.code, 400)

    def test_industry_data_is_isolated(self):
        self.post("/api/leads", {"industry": "gym", "full_name": "Gym lead"})
        self.assertEqual(self.get("/api/leads?industry=salon")[1]["leads"], [])


if __name__ == "__main__":
    unittest.main()
