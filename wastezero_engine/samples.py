"""Built-in realistic multi-file sample repositories for instant WasteZero AI demos."""

from __future__ import annotations

from .models import FileInput

SAMPLES: dict[str, dict] = {
    "ai-saas-monorepo": {
        "id": "ai-saas-monorepo",
        "name": "AI SaaS Monorepo (Docker + CI + OpenAI/Claude)",
        "description": "Full-stack AI web app with bloated Dockerfiles, uncached macOS CI runners, and unoptimized GPT-4 / Claude Opus calls.",
        "files": [
            FileInput(
                path="Dockerfile",
                content=(
                    "FROM python:3.11\n"
                    "WORKDIR /app\n"
                    "RUN apt-get update && apt-get install -y curl git build-essential\n"
                    "COPY requirements.txt .\n"
                    "RUN pip install -r requirements.txt\n"
                    "COPY . .\n"
                    'CMD ["python", "server.py"]\n'
                ),
            ),
            FileInput(
                path=".github/workflows/ci.yml",
                content=(
                    "name: CI\n"
                    "on: [push, pull_request]\n"
                    "jobs:\n"
                    "  test:\n"
                    "    runs-on: macos-latest\n"
                    "    steps:\n"
                    "      - uses: actions/checkout@v4\n"
                    "      - uses: actions/setup-python@v5\n"
                    "        with:\n"
                    "          python-version: '3.11'\n"
                    "      - run: pip install -r requirements.txt\n"
                    "      - run: pytest\n"
                ),
            ),
            FileInput(
                path="services/llm_triage.py",
                content=(
                    "import openai\n"
                    "\n"
                    'SYSTEM_PROMPT = "You are a support ticket classifier. Return JSON category and sentiment."\n'
                    "\n"
                    "def classify_tickets(tickets):\n"
                    "    results = []\n"
                    "    for ticket in tickets:\n"
                    "        resp = openai.chat.completions.create(\n"
                    '            model="gpt-4",\n'
                    "            messages=[\n"
                    '                {"role": "system", "content": SYSTEM_PROMPT},\n'
                    '                {"role": "user", "content": ticket},\n'
                    "            ],\n"
                    "        )\n"
                    "        results.append(resp.choices[0].message.content)\n"
                    "    return results\n"
                ),
            ),
            FileInput(
                path="docker-compose.yml",
                content=(
                    "services:\n"
                    "  api:\n"
                    "    image: myapp/api:latest\n"
                    "    ports:\n"
                    '      - "8000:8000"\n'
                    "  redis:\n"
                    "    image: redis:latest\n"
                ),
            ),
        ],
    },
    "k8s-terraform-platform": {
        "id": "k8s-terraform-platform",
        "name": "Cloud Platform (Kubernetes + Terraform AWS)",
        "description": "Production microservices cluster with static 8-replica pods, 4-core CPU requests, legacy x86 m5/db.m5 instances, and gp2 disks.",
        "files": [
            FileInput(
                path="k8s/deployment.yaml",
                content=(
                    "apiVersion: apps/v1\n"
                    "kind: Deployment\n"
                    "metadata:\n"
                    "  name: checkout-api\n"
                    "spec:\n"
                    "  replicas: 8\n"
                    "  template:\n"
                    "    spec:\n"
                    "      containers:\n"
                    "        - name: api\n"
                    "          image: ghcr.io/acme/checkout:v1.4.2\n"
                    "          imagePullPolicy: Always\n"
                    "          resources:\n"
                    "            requests:\n"
                    '              cpu: "4000m"\n'
                    '              memory: "4Gi"\n'
                ),
            ),
            FileInput(
                path="infra/main.tf",
                content=(
                    'resource "aws_instance" "api_node" {\n'
                    '  ami           = "ami-0c55b159cbfafe1f0"\n'
                    '  instance_type = "m5.2xlarge"\n'
                    "  root_block_device {\n"
                    '    volume_type = "gp2"\n'
                    "    volume_size = 500\n"
                    "  }\n"
                    "}\n"
                    "\n"
                    'resource "aws_db_instance" "primary" {\n'
                    '  engine         = "postgres"\n'
                    '  instance_class = "db.m5.xlarge"\n'
                    "}\n"
                    "\n"
                    'resource "aws_s3_bucket" "uploads" {\n'
                    '  bucket = "acme-prod-uploads"\n'
                    "}\n"
                ),
            ),
            FileInput(
                path="Dockerfile",
                content=(
                    "FROM node:20\n"
                    "WORKDIR /srv\n"
                    "COPY . .\n"
                    "RUN npm install\n"
                    'CMD ["node", "index.js"]\n'
                ),
            ),
        ],
    },
    "clean-green-service": {
        "id": "clean-green-service",
        "name": "GreenOps Reference Service (A+ Optimized)",
        "description": "Well-engineered, low-carbon service using slim images, .dockerignore, cached Linux CI, Graviton, gp3, and mini LLM routing.",
        "files": [
            FileInput(
                path="Dockerfile",
                content=(
                    "FROM python:3.11-slim\n"
                    "WORKDIR /app\n"
                    "COPY requirements.txt .\n"
                    "RUN pip install --no-cache-dir -r requirements.txt\n"
                    "COPY . .\n"
                    'CMD ["python", "app.py"]\n'
                ),
            ),
            FileInput(
                path=".dockerignore",
                content=".git\n__pycache__\n.venv\n*.pyc\n",
            ),
            FileInput(
                path=".github/workflows/ci.yml",
                content=(
                    "name: CI\n"
                    "on: [push, pull_request]\n"
                    "concurrency:\n"
                    "  group: ${{ github.workflow }}-${{ github.ref }}\n"
                    "  cancel-in-progress: true\n"
                    "jobs:\n"
                    "  test:\n"
                    "    runs-on: ubuntu-latest\n"
                    "    timeout-minutes: 10\n"
                    "    steps:\n"
                    "      - uses: actions/checkout@v4\n"
                    "      - uses: actions/setup-python@v5\n"
                    "        with:\n"
                    "          python-version: '3.11'\n"
                    "          cache: 'pip'\n"
                    "      - run: pytest\n"
                ),
            ),
            FileInput(
                path="ai_worker.py",
                content=(
                    "import openai\n"
                    "\n"
                    "def summarize(text):\n"
                    "    return openai.chat.completions.create(\n"
                    '        model="gpt-4o-mini",\n'
                    "        max_tokens=256,\n"
                    '        messages=[{"role": "user", "content": text}],\n'
                    "    )\n"
                ),
            ),
        ],
    },
}


def list_samples() -> list[dict]:
    """Return sample metadata without full file contents."""
    return [
        {
            "id": s["id"],
            "name": s["name"],
            "description": s["description"],
            "file_count": len(s["files"]),
            "files": [f.path for f in s["files"]],
        }
        for s in SAMPLES.values()
    ]


def get_sample(sample_id: str) -> dict:
    if sample_id not in SAMPLES:
        raise KeyError(f"Unknown sample id: {sample_id}")
    return SAMPLES[sample_id]
