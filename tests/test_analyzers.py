"""Unit tests for all 6 WasteZero AI waste analyzers and diff patch generation."""

from __future__ import annotations

import unittest

from wastezero_engine.analyzers import run_all_analyzers
from wastezero_engine.models import FileInput


class TestDockerAnalyzer(unittest.TestCase):
    def test_detects_oversized_image_apt_pip_and_missing_dockerignore(self) -> None:
        files = [
            FileInput(
                path="Dockerfile",
                content=(
                    "FROM python:3.11\n"
                    "RUN apt-get update && apt-get install -y curl\n"
                    "RUN pip install -r requirements.txt\n"
                ),
            )
        ]
        findings = run_all_analyzers(files)
        rule_ids = {f.rule_id for f in findings}
        self.assertEqual(rule_ids, {"DOCKER-001", "DOCKER-002", "DOCKER-003", "DOCKER-004"})
        for f in findings:
            self.assertGreater(f.monthly_usd_saved, 0)
            self.assertGreater(f.monthly_kwh_saved, 0)
            self.assertGreater(f.monthly_co2_kg_saved, 0)
            self.assertIn("+++ b/", f.patch_diff)

    def test_clean_dockerfile_with_dockerignore_has_zero_findings(self) -> None:
        files = [
            FileInput(
                path="Dockerfile",
                content=(
                    "FROM python:3.11-slim\n"
                    "RUN apt-get update && apt-get install --no-install-recommends -y curl && rm -rf /var/lib/apt/lists/*\n"
                    "RUN pip install --no-cache-dir -r requirements.txt\n"
                ),
            ),
            FileInput(path=".dockerignore", content=".git\n__pycache__\n"),
        ]
        self.assertEqual(run_all_analyzers(files), [])


class TestComposeAnalyzer(unittest.TestCase):
    def test_detects_missing_limits_and_latest_tag(self) -> None:
        files = [
            FileInput(
                path="docker-compose.yml",
                content="services:\n  web:\n    image: nginx:latest\n    ports:\n      - '80:80'\n",
            )
        ]
        findings = run_all_analyzers(files)
        rule_ids = {f.rule_id for f in findings}
        self.assertIn("COMPOSE-001", rule_ids)
        self.assertIn("COMPOSE-002", rule_ids)


class TestKubernetesAnalyzer(unittest.TestCase):
    def test_detects_static_replicas_overprovisioned_cpu_and_pull_policy(self) -> None:
        files = [
            FileInput(
                path="k8s/api.yaml",
                content=(
                    "apiVersion: apps/v1\n"
                    "kind: Deployment\n"
                    "metadata:\n"
                    "  name: api\n"
                    "spec:\n"
                    "  replicas: 6\n"
                    "  template:\n"
                    "    spec:\n"
                    "      containers:\n"
                    "        - name: api\n"
                    "          image: myorg/api:1.2.3\n"
                    "          imagePullPolicy: Always\n"
                    "          resources:\n"
                    "            requests:\n"
                    '              cpu: "4000m"\n'
                ),
            )
        ]
        findings = run_all_analyzers(files)
        rule_ids = {f.rule_id for f in findings}
        self.assertEqual(rule_ids, {"K8S-001", "K8S-003", "K8S-004"})
        k8s_hpa = next(f for f in findings if f.rule_id == "K8S-001")
        self.assertIn("HorizontalPodAutoscaler", k8s_hpa.patch_diff)

    def test_detects_missing_resources_block(self) -> None:
        files = [
            FileInput(
                path="k8s/worker.yaml",
                content=(
                    "apiVersion: apps/v1\n"
                    "kind: Deployment\n"
                    "spec:\n"
                    "  replicas: 2\n"
                    "  template:\n"
                    "    spec:\n"
                    "      containers:\n"
                    "        - name: worker\n"
                    "          image: myorg/worker:1.0\n"
                ),
            )
        ]
        findings = run_all_analyzers(files)
        self.assertEqual([f.rule_id for f in findings], ["K8S-002"])


class TestTerraformAnalyzer(unittest.TestCase):
    def test_detects_x86_instance_gp2_and_s3_lifecycle(self) -> None:
        files = [
            FileInput(
                path="infra/main.tf",
                content=(
                    'resource "aws_instance" "web" {\n'
                    '  instance_type = "m5.2xlarge"\n'
                    '  volume_type   = "gp2"\n'
                    "}\n"
                    'resource "aws_s3_bucket" "data" {\n'
                    '  bucket = "my-data-bucket"\n'
                    "}\n"
                ),
            )
        ]
        findings = run_all_analyzers(files)
        rule_ids = {f.rule_id for f in findings}
        self.assertEqual(rule_ids, {"TF-001", "TF-002", "TF-003"})
        tf_inst = next(f for f in findings if f.rule_id == "TF-001")
        self.assertIn("m7g.xlarge", tf_inst.patch_diff)


class TestCIActionsAnalyzer(unittest.TestCase):
    def test_detects_missing_concurrency_cache_timeout_and_macos(self) -> None:
        files = [
            FileInput(
                path=".github/workflows/ci.yml",
                content=(
                    "name: CI\n"
                    "on: [push]\n"
                    "jobs:\n"
                    "  build:\n"
                    "    runs-on: macos-latest\n"
                    "    steps:\n"
                    "      - uses: actions/checkout@v4\n"
                    "      - uses: actions/setup-node@v4\n"
                    "        with:\n"
                    "          node-version: 20\n"
                    "      - run: npm test\n"
                ),
            )
        ]
        findings = run_all_analyzers(files)
        rule_ids = {f.rule_id for f in findings}
        self.assertEqual(rule_ids, {"CI-001", "CI-002", "CI-003", "CI-004"})


class TestLLMTokensAnalyzer(unittest.TestCase):
    def test_detects_flagship_model_unbounded_tokens_no_cache_and_loop(self) -> None:
        files = [
            FileInput(
                path="src/triage.py",
                content=(
                    "import openai\n"
                    'SYSTEM_PROMPT = "Classify ticket sentiment"\n'
                    "def run(items):\n"
                    "    for item in items:\n"
                    "        openai.chat.completions.create(\n"
                    '            model="gpt-4",\n'
                    '            messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": item}],\n'
                    "        )\n"
                ),
            )
        ]
        findings = run_all_analyzers(files)
        rule_ids = {f.rule_id for f in findings}
        self.assertEqual(rule_ids, {"LLM-001", "LLM-002", "LLM-003", "LLM-004"})
        llm_model = next(f for f in findings if f.rule_id == "LLM-001")
        self.assertIn("gpt-4o-mini", llm_model.patch_diff)

    def test_clean_mini_model_with_max_tokens_and_cache(self) -> None:
        files = [
            FileInput(
                path="src/clean_ai.py",
                content=(
                    "import openai\n"
                    "def summarize(text):\n"
                    "    return openai.chat.completions.create(\n"
                    '        model="gpt-4o-mini",\n'
                    "        max_tokens=256,\n"
                    '        messages=[{"role": "user", "content": text}],\n'
                    "    )\n"
                ),
            )
        ]
        self.assertEqual(run_all_analyzers(files), [])


if __name__ == "__main__":
    unittest.main()
