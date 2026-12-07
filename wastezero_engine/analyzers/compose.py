"""Docker Compose waste analyzer (missing resource limits, :latest tags)."""

from __future__ import annotations

import os
import re

from ..carbon import compute_impact
from ..diff_util import make_unified_diff
from ..models import FileInput, Finding


def _is_compose(path: str) -> bool:
    base = os.path.basename(path).lower()
    return ("compose" in base) and (base.endswith(".yml") or base.endswith(".yaml"))


def analyze_compose(files: list[FileInput]) -> list[Finding]:
    findings: list[Finding] = []
    for f in files:
        if not _is_compose(f.path):
            continue
        lines = f.content.splitlines()

        # Rule COMPOSE-001: Missing deploy.resources.limits
        if "services:" in f.content and "limits:" not in f.content and "mem_limit:" not in f.content:
            # Find first service under services:
            svc_line = 1
            for idx, line in enumerate(lines, start=1):
                if re.match(r"^  [a-zA-Z0-9_-]+:\s*$", line):
                    svc_line = idx
                    break
            insert_block = (
                "    deploy:\n"
                "      resources:\n"
                "        limits:\n"
                "          cpus: '1.0'\n"
                "          memory: 512M"
            )
            patched_lines = list(lines)
            # Insert right after first service block's image/build line
            insert_at = min(svc_line, len(patched_lines))
            patched_lines.insert(insert_at, insert_block)
            patched_content = "\n".join(patched_lines) + "\n"
            usd, kwh, co2 = compute_impact(36.0, 58.0)

            findings.append(
                Finding(
                    rule_id="COMPOSE-001",
                    category="compose",
                    severity="medium",
                    title="Docker Compose services lack CPU/memory resource limits",
                    file_path=f.path,
                    line=svc_line,
                    evidence="No `deploy.resources.limits` or `mem_limit` configured.",
                    recommendation=(
                        "Set explicit CPU and memory caps per service to prevent runaway memory leaks "
                        "and over-allocated host capacity."
                    ),
                    monthly_usd_saved=usd,
                    monthly_kwh_saved=kwh,
                    monthly_co2_kg_saved=co2,
                    patch_diff=make_unified_diff(f.path, f.content, patched_content),
                    patched_snippet=insert_block,
                    assumptions="Right-sizing unbounded container hosts avoids ~20–30% idle RAM overprovisioning.",
                )
            )

        # Rule COMPOSE-002: Unpinned :latest image tag
        for idx, line in enumerate(lines, start=1):
            m = re.match(r"^(\s*image:\s*)([a-zA-Z0-9._/-]+):latest(\s*)$", line)
            if m:
                pinned = f"{m.group(1)}{m.group(2)}:stable-slim{m.group(3)}"
                patched_lines = list(lines)
                patched_lines[idx - 1] = pinned
                patched_content = "\n".join(patched_lines) + "\n"
                usd, kwh, co2 = compute_impact(8.5, 13.0)

                findings.append(
                    Finding(
                        rule_id="COMPOSE-002",
                        category="compose",
                        severity="low",
                        title=f"Unpinned `:latest` tag on `{m.group(2)}` forces redundant registry pulls",
                        file_path=f.path,
                        line=idx,
                        evidence=line.strip(),
                        recommendation="Pin an immutable release/slim tag to maximize registry & layer cache reuse.",
                        monthly_usd_saved=usd,
                        monthly_kwh_saved=kwh,
                        monthly_co2_kg_saved=co2,
                        patch_diff=make_unified_diff(f.path, f.content, patched_content),
                        patched_snippet=pinned.strip(),
                        assumptions="Avoids unnecessary image re-pulls and surprise bloated upstream updates.",
                    )
                )
                break

    return findings
