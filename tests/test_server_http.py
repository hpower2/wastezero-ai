"""Live HTTP integration tests for WasteZero AI ThreadingHTTPServer."""

from __future__ import annotations

import json
import threading
import unittest
import urllib.error
import urllib.request

from app import create_server


class TestLiveHttpServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = create_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)

    def _get(self, path: str) -> tuple[int, str]:
        with urllib.request.urlopen(f"{self.base_url}{path}", timeout=5) as resp:
            return resp.status, resp.read().decode("utf-8")

    def _post_json(self, path: str, payload: dict) -> tuple[int, dict]:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.loads(e.read().decode("utf-8"))

    def test_dashboard_html_and_health(self) -> None:
        status, html = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn("WasteZero AI", html)
        self.assertIn("Arbiter Hacks V1", html)

        h_status, h_body = self._get("/api/health")
        self.assertEqual(h_status, 200)
        h_json = json.loads(h_body)
        self.assertEqual(h_json["status"], "ok")

    def test_samples_list_and_scan(self) -> None:
        status, raw = self._get("/api/samples")
        self.assertEqual(status, 200)
        samples = json.loads(raw)["samples"]
        self.assertEqual(len(samples), 3)

        s_status, report = self._post_json("/api/scan/sample", {"sample_id": "k8s-terraform-platform"})
        self.assertEqual(s_status, 200)
        self.assertGreater(report["total_monthly_usd_saved"], 400.0)
        self.assertGreater(report["total_monthly_co2_kg_saved"], 150.0)
        self.assertTrue(report["combined_patch_diff"])
        self.assertIn("# WasteZero AI Audit Report", report["markdown_report"])

    def test_custom_manifest_scan_and_errors(self) -> None:
        c_status, report = self._post_json(
            "/api/scan/custom",
            {
                "target": "custom/test",
                "files": [
                    {"path": "Dockerfile", "content": "FROM python:3.12\nRUN pip install flask\n"},
                    {"path": "infra/db.tf", "content": 'resource "aws_db_instance" "x" {\n  instance_class = "db.m5.large"\n}\n'},
                ],
            },
        )
        self.assertEqual(c_status, 200)
        rules = {f["rule_id"] for f in report["findings"]}
        self.assertIn("DOCKER-001", rules)
        self.assertIn("DOCKER-003", rules)
        self.assertIn("TF-001", rules)

        bad_status, err = self._post_json("/api/scan/sample", {"sample_id": "nonexistent"})
        self.assertEqual(bad_status, 404)
        self.assertIn("error", err)

        bad_gh, err_gh = self._post_json("/api/scan/github", {"repo": "invalid_repo_format"})
        self.assertEqual(bad_gh, 400)
        self.assertIn("error", err_gh)


if __name__ == "__main__":
    unittest.main()
