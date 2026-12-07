"""Unit tests for carbon calculations, scanner orchestration, GitHub parser, and CLI."""

from __future__ import annotations

import os
import tempfile
import unittest

from wastezero_engine.carbon import co2_equivalents, compute_impact, score_to_grade
from wastezero_engine.github_fetcher import is_interesting_path, parse_github_repo
from wastezero_engine.samples import get_sample, list_samples
from wastezero_engine.scanner import render_markdown_report, scan_files, scan_local_directory


class TestCarbonAndGrades(unittest.TestCase):
    def test_compute_impact_and_equivalents(self) -> None:
        usd, kwh, co2 = compute_impact(100.0, 200.0)
        self.assertEqual(usd, 100.0)
        self.assertEqual(kwh, 200.0)
        self.assertAlmostEqual(co2, 83.6, places=2)
        trees, miles = co2_equivalents(co2 * 12)
        self.assertGreater(trees, 40.0)
        self.assertGreater(miles, 2000.0)

    def test_score_to_grade(self) -> None:
        self.assertEqual(score_to_grade(0), "A+")
        self.assertEqual(score_to_grade(10), "A")
        self.assertEqual(score_to_grade(25), "B")
        self.assertEqual(score_to_grade(45), "C")
        self.assertEqual(score_to_grade(65), "D")
        self.assertEqual(score_to_grade(90), "F")


class TestGithubParserAndFilter(unittest.TestCase):
    def test_parse_github_repo_variants(self) -> None:
        self.assertEqual(parse_github_repo("https://github.com/hpower2/wastezero-ai"), ("hpower2", "wastezero-ai"))
        self.assertEqual(parse_github_repo("https://github.com/hpower2/wastezero-ai.git"), ("hpower2", "wastezero-ai"))
        self.assertEqual(parse_github_repo("pallets/flask"), ("pallets", "flask"))
        with self.assertRaises(ValueError):
            parse_github_repo("not-a-valid-repo")

    def test_is_interesting_path(self) -> None:
        self.assertTrue(is_interesting_path("Dockerfile"))
        self.assertTrue(is_interesting_path(".github/workflows/ci.yml"))
        self.assertTrue(is_interesting_path("infra/main.tf"))
        self.assertTrue(is_interesting_path("src/llm_agent.py"))
        self.assertFalse(is_interesting_path("node_modules/pkg/Dockerfile"))
        self.assertFalse(is_interesting_path("docs/logo.png"))


class TestScannerAndSamples(unittest.TestCase):
    def test_builtin_samples_produce_expected_grades(self) -> None:
        samples = list_samples()
        self.assertEqual(len(samples), 3)

        monorepo = get_sample("ai-saas-monorepo")
        rep_mono = scan_files(monorepo["files"], target=monorepo["name"], source_type="sample")
        self.assertGreaterEqual(len(rep_mono.findings), 10)
        self.assertGreater(rep_mono.total_monthly_usd_saved, 500.0)
        self.assertIn("WasteZero AI Audit Report", render_markdown_report(rep_mono))

        green = get_sample("clean-green-service")
        rep_green = scan_files(green["files"], target=green["name"], source_type="sample")
        self.assertEqual(rep_green.efficiency_grade, "A+")
        self.assertEqual(rep_green.waste_score, 0)
        self.assertEqual(len(rep_green.findings), 0)

    def test_scan_local_directory(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            df_path = os.path.join(tmpdir, "Dockerfile")
            with open(df_path, "w", encoding="utf-8") as fh:
                fh.write("FROM node:20\nRUN npm install\n")
            report = scan_local_directory(tmpdir)
            self.assertEqual(report.source_type, "local")
            self.assertGreaterEqual(report.files_scanned, 1)
            self.assertIn("DOCKER-001", {f.rule_id for f in report.findings})


if __name__ == "__main__":
    unittest.main()
