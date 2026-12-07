# Arbiter Hacks V1 — Ready-to-Paste Devpost Submission Brief

- **Project Name:** WasteZero AI
- **Tagline:** Autonomous Compute, Cloud, CI/CD & LLM Token-Waste Auditor with Auto-Generated Unified Diff Patches
- **Track:** Theme Track — **Rethinking Waste**
- **Public Repository:** https://github.com/hpower2/wastezero-ai
- **Built With:** `python`, `html5`, `css3`, `javascript`, `github-api`, `docker`, `kubernetes`, `terraform`, `github-actions`, `finops`, `greenops`

---

## Required Theme Track Paragraph (Problem Targeted & How We Measure Success)

> **Paste directly into the Devpost Theme Track requirement section:**

WasteZero AI targets **digital & compute waste**—specifically the 30–45% of cloud server energy, container registry bandwidth, CI/CD runner minutes, and GPU LLM inference tokens burned by avoidable misconfigurations in software repositories (oversized base images, idle static Kubernetes replicas, legacy x86 instances, uncached CI pipelines, and flagship LLMs called inside loops for routine tasks). We measure whether WasteZero AI worked using four concrete, verifiable before-and-after metrics when a team applies our generated `.patch` diffs: (1) **Waste Score & Efficiency Grade delta** (e.g., moving a repo from Grade F / Score 100 to Grade A+ / Score 0), (2) **direct cloud & LLM billing reduction** in USD/month across AWS/GCP, GitHub Actions, and OpenAI/Anthropic/Gemini invoices, (3) **measured resource footprint drop** (Docker image MB reduction, CI workflow duration reduction in seconds, and output tokens per request), and (4) **estimated kWh and kg CO2e prevented** computed transparently from IEA global grid intensity (0.418 kg CO2e/kWh) and US EPA equivalencies.

---

## Written Description (What It Does, How We Built It, What's Next)

### Inspiration
When people think of waste, they picture landfills—yet global datacenters already consume over 400 TWh/year, and AI inference is accelerating that curve. Every day, developers accidentally ship 900 MB `python:3.11` containers without `.dockerignore`, leave 8 static Kubernetes pods idling at 3 AM with no autoscaler, pay 10x for `macos-latest` CI runners on Linux-compatible tests, and call `gpt-4` inside `for` loops without `max_tokens` or prompt caching. Existing FinOps dashboards only tell you *after* the bill arrives. We wanted to stop compute waste **at the source—in code—before it ever deploys**.

### What It Does
**WasteZero AI** is a zero-dependency Python 3 CLI and dark-mode SaaS dashboard that audits any **public GitHub repository**, **local directory**, or **pasted manifest/code snippet** across 6 domains:
1. **Docker & `.dockerignore`** (`DOCKER-001`..`004`): Detects bloated base images, unpruned `apt-get` caches, `pip install` without `--no-cache-dir`, and missing `.dockerignore` files.
2. **Docker Compose** (`COMPOSE-001`..`002`): Flags unbounded container memory/CPU and unpinned `:latest` tags.
3. **Kubernetes** (`K8S-001`..`004`): Flags static high `replicas` without a `HorizontalPodAutoscaler`, missing `resources.requests/limits`, over-provisioned CPU allocations, and `imagePullPolicy: Always`.
4. **Terraform** (`TF-001`..`003`): Identifies legacy x86 EC2/RDS/GCE instances eligible for ARM64 Graviton migration, legacy `gp2` EBS volumes (`gp3` saves 20% instantly), and S3 buckets missing lifecycle tiering.
5. **GitHub Actions CI/CD** (`CI-001`..`004`): Catches missing `concurrency.cancel-in-progress`, uncached `setup-node`/`setup-python`, missing `timeout-minutes` (preventing 6-hour zombie hangs), and expensive `macos-*` runners.
6. **LLM Token & GPU Waste** (`LLM-001`..`004`): Flags flagship models (`gpt-4`, `gpt-4o`, `claude-3-opus`) used for routine classification/summarization tasks, missing `max_tokens` caps, static system prompts without prompt caching, and per-item LLM calls inside loops.

For every finding, WasteZero AI calculates monthly & annual **USD, kWh, and kg CO2e saved** and generates a **git-compatible unified diff patch** (`--- a/...`, `+++ b/...`) ready to copy or download as `wastezero.patch`.

### How We Built It
- **Zero-dependency Python 3 standard library**: Engineered with `urllib.request`, `difflib`, `http.server.ThreadingHTTPServer`, `dataclasses`, and `unittest` so anyone—including judges—can clone and run `python3 -u app.py` with zero `pip install` friction.
- **Modular Analyzer Pipeline**: Six independent rule modules under `wastezero_engine/analyzers/` feed into a unified scoring & carbon accounting engine (`wastezero_engine/carbon.py`) using IEA grid intensity (`0.418 kg CO2e/kWh`) and US EPA tree/vehicle equivalencies.
- **Live GitHub API Fetcher**: `wastezero_engine/github_fetcher.py` queries the GitHub Trees API, prioritizes infrastructure and LLM source files, and scans live public repositories in seconds.
- **Self-Contained Dark-Mode Web Dashboard**: `web/index.html` renders KPI cards, category savings charts, filterable findings, syntax-highlighted unified diffs, and 1-click `.patch` / `.md` / `.json` downloads.
- **Automated Verification**: 18 unit and live HTTP server integration tests (`python3 -u -m unittest discover -s tests -v`) verify every analyzer, diff patch, carbon calculation, and API endpoint.

### What's Next
- **GitHub App / PR Bot**: Automatically comment on pull requests with WasteZero's Markdown audit and offer 1-click "Apply Suggestion" commits.
- **Region-Aware Carbon Intensity**: Pull live Electricity Maps / WattTime grid carbon intensity by AWS/GCP region (e.g., `us-west-2` hydro vs. `us-east-1`).
- **Telemetry-Backed Right-Sizing**: Ingest Prometheus / CloudWatch P95 CPU & token telemetry to refine static estimates with live workload curves.

---

## 2.5-Minute Demo Video Script (For YouTube / Vimeo Requirement)

- **0:00 – 0:25 | The Hook & Waste Problem**: Show the WasteZero AI dashboard (`http://127.0.0.1:8080`). Explain that 30–45% of cloud compute, CI minutes, and AI tokens are wasted by silent code misconfigurations—burning money and datacenter electricity before code even ships.
- **0:25 – 1:05 | 1-Click Monorepo Audit & Auto-Patches**: Click **AI SaaS Monorepo** in the dashboard. Highlight the KPI cards (`$913/mo` / `$10,956/yr` saved, `741 kWh/mo`, `309.7 kg CO2e/mo` ≈ `170.7` mature trees/yr, Grade F). Filter by `LLM` and `DOCKER`, show the syntax-highlighted unified diff patches (`gpt-4` → `gpt-4o-mini`, `python:3.11` → `python:3.11-slim`, adding `.dockerignore`), and click **Copy Patch** + **Download `.patch`**.
- **1:05 – 1:45 | Live Public GitHub Repo Scan**: Switch to **Live Public GitHub Repo**, click `pallets/flask` (or paste any live repo URL), and show WasteZero fetching real files from the GitHub API and auditing them in real time.
- **1:45 – 2:15 | CLI & A+ GreenOps Verification**: Switch to terminal, run `python3 -u wastezero.py scan --sample clean-green-service` (shows Grade A+, 0 waste) and `python3 -u -m unittest discover -s tests -v` (18/18 tests passing in 0.5s).
- **2:15 – 2:30 | Closing**: Summarize: zero dependencies, real diffs, measurable USD + kWh + CO2e impact—rethinking waste at the source.
