"""Dockerfile and .dockerignore compute/storage/bandwidth waste analyzer."""

from __future__ import annotations

import os
import re

from ..carbon import compute_impact
from ..diff_util import make_new_file_diff, make_unified_diff
from ..models import FileInput, Finding

# Base image -> (slim replacement, size reduction MB, monthly USD, monthly kWh)
OVERSIZED_IMAGES = {
    "python": ("slim", 850, 28.0, 42.0),
    "node": ("alpine", 920, 32.0, 48.0),
    "golang": ("alpine", 560, 22.0, 34.0),
    "ruby": ("slim", 740, 24.0, 36.0),
    "openjdk": ("slim", 480, 20.0, 30.0),
    "php": ("alpine", 420, 18.0, 27.0),
    "ubuntu": ("alpine", 65, 12.0, 18.0),
    "debian": ("bookworm-slim", 55, 10.0, 15.0),
}

RECOMMENDED_DOCKERIGNORE = """.git
.github
node_modules
__pycache__
*.pyc
.venv
venv
.env
.env.*
dist
build
coverage
.pytest_cache
*.log
.DS_Store
"""


def _is_dockerfile(path: str) -> bool:
    base = os.path.basename(path).lower()
    return base == "dockerfile" or base.startswith("dockerfile.") or base.endswith(".dockerfile")


def analyze_docker(files: list[FileInput]) -> list[Finding]:
    findings: list[Finding] = []
    dockerfiles = [f for f in files if _is_dockerfile(f.path)]
    if not dockerfiles:
        return findings

    all_paths = {f.path.replace("\\", "/").removeprefix("./").lower() for f in files}

    for df in dockerfiles:
        lines = df.content.splitlines()
        norm_dir = os.path.dirname(df.path.replace("\\", "/").removeprefix("./")).lower()
        expected_ignore = f"{norm_dir}/.dockerignore" if norm_dir else ".dockerignore"

        # Rule DOCKER-001: Oversized base image
        for idx, line in enumerate(lines, start=1):
            m = re.match(r"^\s*FROM\s+(?:--platform=\S+\s+)?([a-zA-Z0-9._/-]+)(?::([a-zA-Z0-9._-]+))?(.*)$", line, re.I)
            if not m:
                continue
            image_raw = m.group(1).lower()
            tag = (m.group(2) or "latest").lower()
            rest = m.group(3) or ""
            image_base = image_raw.split("/")[-1]

            if image_base in OVERSIZED_IMAGES and not any(
                slim_tok in tag for slim_tok in ("slim", "alpine", "distroless", "scratch", "minimal")
            ):
                suffix, mb_saved, usd_est, kwh_est = OVERSIZED_IMAGES[image_base]
                if image_base in ("ubuntu", "debian"):
                    new_image = f"debian:{suffix}" if image_base == "debian" else "alpine:3.20"
                elif tag == "latest":
                    new_image = f"{image_raw}:{suffix}"
                else:
                    new_image = f"{image_raw}:{tag}-{suffix}"

                new_line = f"FROM {new_image}{rest}"
                patched_lines = list(lines)
                patched_lines[idx - 1] = new_line
                patched_content = "\n".join(patched_lines) + "\n"
                usd, kwh, co2 = compute_impact(usd_est, kwh_est)

                findings.append(
                    Finding(
                        rule_id="DOCKER-001",
                        category="docker",
                        severity="high",
                        title=f"Oversized base image `{image_raw}:{tag}` (~{mb_saved} MB bloat per pull)",
                        file_path=df.path,
                        line=idx,
                        evidence=line.strip(),
                        recommendation=(
                            f"Switch to `{new_image}` to shed ~{mb_saved} MB of unused OS packages, "
                            "cutting CI build times, container registry egress, and cold-start energy."
                        ),
                        monthly_usd_saved=usd,
                        monthly_kwh_saved=kwh,
                        monthly_co2_kg_saved=co2,
                        patch_diff=make_unified_diff(df.path, df.content, patched_content),
                        patched_snippet=new_line,
                        assumptions="Assumes ~250 CI builds + cluster pulls/month across staging & prod.",
                    )
                )

        # Rule DOCKER-002: apt-get install without --no-install-recommends or list cleanup
        for idx, line in enumerate(lines, start=1):
            if "apt-get install" in line and ("--no-install-recommends" not in line or "/var/lib/apt/lists" not in line):
                cleaned = line
                if "--no-install-recommends" not in cleaned:
                    cleaned = cleaned.replace("apt-get install", "apt-get install --no-install-recommends", 1)
                if "/var/lib/apt/lists" not in cleaned:
                    cleaned = cleaned.rstrip() + " && rm -rf /var/lib/apt/lists/*"
                patched_lines = list(lines)
                patched_lines[idx - 1] = cleaned
                patched_content = "\n".join(patched_lines) + "\n"
                usd, kwh, co2 = compute_impact(11.5, 18.0)

                findings.append(
                    Finding(
                        rule_id="DOCKER-002",
                        category="docker",
                        severity="medium",
                        title="Unpruned `apt-get install` layer leaves package cache & recommended bloat",
                        file_path=df.path,
                        line=idx,
                        evidence=line.strip(),
                        recommendation=(
                            "Pass `--no-install-recommends` and remove `/var/lib/apt/lists/*` in the same RUN layer "
                            "to shrink image layers by 80–200 MB."
                        ),
                        monthly_usd_saved=usd,
                        monthly_kwh_saved=kwh,
                        monthly_co2_kg_saved=co2,
                        patch_diff=make_unified_diff(df.path, df.content, patched_content),
                        patched_snippet=cleaned.strip(),
                        assumptions="Saves ~140 MB per build layer across CI & registry storage.",
                    )
                )
                break

        # Rule DOCKER-003: pip install without --no-cache-dir
        for idx, line in enumerate(lines, start=1):
            if re.search(r"\bpip3?\s+install\b", line) and "--no-cache-dir" not in line:
                cleaned = re.sub(r"\b(pip3?\s+install)\b", r"\1 --no-cache-dir", line, count=1)
                patched_lines = list(lines)
                patched_lines[idx - 1] = cleaned
                patched_content = "\n".join(patched_lines) + "\n"
                usd, kwh, co2 = compute_impact(9.0, 14.0)

                findings.append(
                    Finding(
                        rule_id="DOCKER-003",
                        category="docker",
                        severity="medium",
                        title="`pip install` caches wheel archives inside container image",
                        file_path=df.path,
                        line=idx,
                        evidence=line.strip(),
                        recommendation="Add `--no-cache-dir` to avoid baking tens/hundreds of MB of wheel cache into every image.",
                        monthly_usd_saved=usd,
                        monthly_kwh_saved=kwh,
                        monthly_co2_kg_saved=co2,
                        patch_diff=make_unified_diff(df.path, df.content, patched_content),
                        patched_snippet=cleaned.strip(),
                        assumptions="Avoids 50–300 MB of dead pip cache replicated in every deployment.",
                    )
                )
                break

        # Rule DOCKER-004: Missing .dockerignore alongside Dockerfile
        if expected_ignore not in all_paths and ".dockerignore" not in all_paths:
            usd, kwh, co2 = compute_impact(19.0, 29.0)
            ignore_path = expected_ignore
            findings.append(
                Finding(
                    rule_id="DOCKER-004",
                    category="docker",
                    severity="high",
                    title="Missing `.dockerignore` sends `.git`, `node_modules`, and caches into build context",
                    file_path=df.path,
                    line=1,
                    evidence=f"No `{ignore_path}` found alongside `{df.path}`",
                    recommendation=(
                        "Add a `.dockerignore` file to prevent gigabytes of local artifacts and `.git` history "
                        "from invalidating Docker layer caches on every build."
                    ),
                    monthly_usd_saved=usd,
                    monthly_kwh_saved=kwh,
                    monthly_co2_kg_saved=co2,
                    patch_diff=make_new_file_diff(ignore_path, RECOMMENDED_DOCKERIGNORE),
                    patched_snippet=RECOMMENDED_DOCKERIGNORE.strip(),
                    assumptions="Prevents frequent Docker layer cache misses (~35% fewer full rebuilds).",
                )
            )

    return findings
