# WasteZero AI

> **Autonomous Compute, Cloud, CI/CD & LLM Token-Waste Auditor**  
> Built for **Arbiter Hacks V1 — Theme Track: Rethinking Waste**

[![Python 3](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://python.org)
[![Zero Dependencies](https://img.shields.io/badge/Dependencies-Zero%20(stdlib%20only)-10b981)](#quick-start)
[![License: MIT](https://img.shields.io/badge/License-MIT-06b6d4)](LICENSE)

Software infrastructure and AI workloads silently waste **30–45% of global cloud compute, CI runner minutes, and GPU inference tokens**—turning bloated Docker images, idle Kubernetes replicas, legacy x86 VMs, uncached CI builds, and over-provisioned flagship LLM calls into unnecessary electricity draw and CO2e emissions.

**WasteZero AI** scans any **local directory**, **live public GitHub repository**, or **pasted manifest/code file** in seconds, pinpoints concrete waste patterns across **6 domains (21 rules)**, calculates monthly & annual **USD + kWh + kg CO2e** savings (plus EPA mature tree & car-mile equivalents), and generates **ready-to-apply `git apply` unified diff patches**.

---

## Key Features

- **Zero-Dependency Python 3 Engine**: Runs out-of-the-box with Python's standard library—no `pip install`, no API keys required to evaluate.
- **6 Specialized Waste Analyzers (21 Actionable Rules)**:
  - **Docker (`DOCKER-001`..`004`)**: Oversized base images (`python:3.11` → `slim`, `node:20` → `alpine`), unpruned `apt-get` layers, `pip install` without `--no-cache-dir`, missing `.dockerignore`.
  - **Docker Compose (`COMPOSE-001`..`002`)**: Missing `deploy.resources.limits`, unpinned `:latest` tags.
  - **Kubernetes (`K8S-001`..`004`)**: Static high `replicas` without `HorizontalPodAutoscaler`, missing `resources.requests/limits`, over-provisioned CPU cores (`>= 2000m`), `imagePullPolicy: Always`.
  - **Terraform (`TF-001`..`003`)**: Legacy x86 EC2/RDS/GCE instances → ARM64 Graviton (`m5` → `m7g`, `t3` → `t4g`), `gp2` → `gp3` EBS volumes, S3 buckets without lifecycle tiering & multipart abort.
  - **GitHub Actions CI (`CI-001`..`004`)**: Missing `concurrency.cancel-in-progress`, uncached `setup-node`/`setup-python`, missing `timeout-minutes` (preventing 6-hour zombie runners), 10x-cost `macos-*` runners.
  - **LLM Token Waste (`LLM-001`..`004`)**: Flagship models (`gpt-4`, `gpt-4o`, `claude-3-opus`, `o1-preview`) used for routine classification/summarization → `gpt-4o-mini`/`gemini-2.5-flash`/`claude-3-5-haiku`, unbounded generation without `max_tokens`, static system prompts without prompt caching, per-item LLM calls inside loops.
- **Interactive Dark-Mode Web Dashboard (`app.py`)**:
  - **1-Click Demo Repos** (AI SaaS Monorepo, K8s + Terraform Platform, A+ GreenOps Reference)
  - **Live Public GitHub Repo Scanner** (fetches trees & raw manifests via GitHub REST API)
  - **Custom Manifest / Code Editor** for instant live auditing
  - **Syntax-Highlighted Unified Diffs** with 1-click Copy Patch + Download `.patch`, `.md`, and `.json` exports
- **Full CLI (`wastezero.py`)**: Integrate directly into local workflows or CI pull-request checks.

---

## Quick Start

### 1. Launch the Dark-Mode Web Dashboard
```bash
python3 -u app.py --port 8080
```
Open **http://127.0.0.1:8080** in your browser.

### 2. Run from the CLI
```bash
# Audit a built-in realistic sample repo
python3 -u wastezero.py scan --sample ai-saas-monorepo

# Audit any public GitHub repository live and export a git-applyable patch
python3 -u wastezero.py scan --github pallets/flask --write-patch wastezero.patch

# Audit a local project directory and output a Markdown FinOps/GreenOps report
python3 -u wastezero.py scan --dir /path/to/your/repo --format markdown
```

### 3. Run the Automated Test Suite
```bash
python3 -u -m unittest discover -s tests -v
```

---

## Impact & Carbon Methodology

WasteZero AI converts compute, storage, CI, and GPU inference reductions into transparent, auditable environmental metrics:

- **Grid Carbon Intensity**: `0.418 kg CO2e / kWh` (IEA global electricity grid average)
- **Datacenter PUE**: `1.20` (hyperscale baseline)
- **Tree Equivalence**: `21.77 kg CO2e / mature tree / year` (US EPA)
- **Vehicle Equivalence**: `0.400 kg CO2e / passenger car mile` (US EPA)

---

## Project Structure

```text
wastezero-ai/
├── app.py                     # ThreadingHTTPServer dashboard & JSON REST API
├── wastezero.py               # CLI (scan local/GitHub/sample, export patches, serve)
├── web/
│   └── index.html             # Self-contained dark-mode FinOps/GreenOps dashboard
├── wastezero_engine/
│   ├── carbon.py              # USD, kWh, CO2e, tree/mile equivalence model
│   ├── diff_util.py           # Git-compatible unified diff generator
│   ├── github_fetcher.py      # Zero-dep GitHub REST API tree & file fetcher
│   ├── models.py              # AuditReport, Finding, CategorySummary dataclasses
│   ├── samples.py             # 3 realistic multi-file demo repositories
│   ├── scanner.py             # Orchestrator + Markdown/JSON report exporter
│   └── analyzers/
│       ├── docker.py          # Dockerfile & .dockerignore rules
│       ├── compose.py         # Docker Compose rules
│       ├── kubernetes.py      # Kubernetes workload & HPA rules
│       ├── terraform.py       # AWS/GCP Terraform compute & storage rules
│       ├── ci_actions.py      # GitHub Actions runner/cache/timeout rules
│       └── llm_tokens.py      # Python & JS/TS LLM model/token/cache rules
├── tests/
│   ├── test_analyzers.py      # Unit tests for all 6 analyzers & patch diffs
│   ├── test_scanner_carbon.py # Carbon math, local dir scan, GitHub URL parser tests
│   └── test_server_http.py    # Live HTTP server integration tests
├── README.md
├── SUBMISSION_BRIEF.md        # Ready-to-paste Devpost submission & demo script
└── LICENSE
```
