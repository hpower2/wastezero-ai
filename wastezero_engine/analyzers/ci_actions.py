"""GitHub Actions (.github/workflows/*.yml) CI runner & cache waste analyzer."""

from __future__ import annotations

import re

from ..carbon import compute_impact
from ..diff_util import make_unified_diff
from ..models import FileInput, Finding


def _is_gha_workflow(path: str) -> bool:
    norm = path.replace("\\", "/").lower()
    return ".github/workflows/" in norm and (norm.endswith(".yml") or norm.endswith(".yaml"))


def analyze_ci_actions(files: list[FileInput]) -> list[Finding]:
    findings: list[Finding] = []
    for f in files:
        if not _is_gha_workflow(f.path):
            continue
        lines = f.content.splitlines()

        # Rule CI-001: Missing concurrency cancel-in-progress (redundant builds on rapid pushes)
        if "concurrency:" not in f.content and "cancel-in-progress" not in f.content:
            insert_at = 0
            for idx, line in enumerate(lines):
                if line.startswith("jobs:"):
                    insert_at = idx
                    break
            conc_block = (
                "concurrency:\n"
                "  group: ${{ github.workflow }}-${{ github.ref }}\n"
                "  cancel-in-progress: true\n"
            )
            patched_lines = list(lines)
            patched_lines.insert(insert_at, conc_block)
            patched_content = "\n".join(patched_lines) + "\n"
            usd, kwh, co2 = compute_impact(34.0, 56.0)

            findings.append(
                Finding(
                    rule_id="CI-001",
                    category="ci",
                    severity="high",
                    title="Workflow missing `concurrency.cancel-in-progress` wastes CI runs on superseded commits",
                    file_path=f.path,
                    line=max(1, insert_at + 1),
                    evidence="No `concurrency:` block found in workflow.",
                    recommendation=(
                        "Add `concurrency` with `cancel-in-progress: true` so pushing a new commit to a PR "
                        "immediately cancels obsolete in-flight jobs."
                    ),
                    monthly_usd_saved=usd,
                    monthly_kwh_saved=kwh,
                    monthly_co2_kg_saved=co2,
                    patch_diff=make_unified_diff(f.path, f.content, patched_content),
                    patched_snippet=conc_block.strip(),
                    assumptions="Cancels ~25–35% of redundant PR CI runs across active branches.",
                )
            )

        # Rule CI-002: Uncached actions/setup-node or actions/setup-python
        for idx, line in enumerate(lines, start=1):
            m = re.search(r"uses:\s*actions/setup-(node|python)@", line)
            if not m:
                continue
            runtime = m.group(1)
            cache_val = "npm" if runtime == "node" else "pip"
            # Check next 6 lines for `cache:`
            window = "\n".join(lines[idx : min(len(lines), idx + 6)])
            if "cache:" not in window:
                indent = re.match(r"^(\s*)", line).group(1)
                if "with:" in window:
                    # Insert cache right after `with:`
                    patched_lines = list(lines)
                    for j in range(idx, min(len(lines), idx + 6)):
                        if "with:" in lines[j]:
                            sub_indent = re.match(r"^(\s*)", lines[j]).group(1) + "  "
                            patched_lines.insert(j + 1, f"{sub_indent}cache: '{cache_val}'")
                            break
                else:
                    patched_lines = list(lines)
                    patched_lines.insert(idx, f"{indent}with:\n{indent}  cache: '{cache_val}'")
                patched_content = "\n".join(patched_lines) + "\n"
                usd, kwh, co2 = compute_impact(26.0, 44.0)

                findings.append(
                    Finding(
                        rule_id="CI-002",
                        category="ci",
                        severity="high",
                        title=f"`actions/setup-{runtime}` runs without dependency caching (`cache: '{cache_val}'`)",
                        file_path=f.path,
                        line=idx,
                        evidence=line.strip(),
                        recommendation=(
                            f"Enable built-in `cache: '{cache_val}'` to avoid re-downloading and rebuilding "
                            "hundreds of packages on every CI run."
                        ),
                        monthly_usd_saved=usd,
                        monthly_kwh_saved=kwh,
                        monthly_co2_kg_saved=co2,
                        patch_diff=make_unified_diff(f.path, f.content, patched_content),
                        patched_snippet=f"with:\n  cache: '{cache_val}'",
                        assumptions="Cuts average CI build time by 45–90 seconds across ~400 runs/month.",
                    )
                )
                break

        # Rule CI-003: Missing timeout-minutes (default GitHub Actions timeout is 360 mins = 6 hours!)
        if "jobs:" in f.content and "timeout-minutes:" not in f.content:
            runs_idx = 1
            for idx, line in enumerate(lines, start=1):
                if "runs-on:" in line:
                    runs_idx = idx
                    break
            indent = re.match(r"^(\s*)", lines[runs_idx - 1]).group(1)
            patched_lines = list(lines)
            patched_lines.insert(runs_idx, f"{indent}timeout-minutes: 15")
            patched_content = "\n".join(patched_lines) + "\n"
            usd, kwh, co2 = compute_impact(18.0, 30.0)

            findings.append(
                Finding(
                    rule_id="CI-003",
                    category="ci",
                    severity="medium",
                    title="CI job relies on 360-minute (6-hour) default timeout — zombie hangs burn runners",
                    file_path=f.path,
                    line=runs_idx,
                    evidence="No `timeout-minutes` set on workflow job.",
                    recommendation="Set `timeout-minutes: 15` (or 2x normal runtime) so hung tests fail fast instead of burning 6 hours of runner CPU.",
                    monthly_usd_saved=usd,
                    monthly_kwh_saved=kwh,
                    monthly_co2_kg_saved=co2,
                    patch_diff=make_unified_diff(f.path, f.content, patched_content),
                    patched_snippet="timeout-minutes: 15",
                    assumptions="Prevents ~2–4 hung CI runs/month from hitting the 6-hour default limit.",
                )
            )

        # Rule CI-004: Expensive macos-latest runner (10x GitHub Actions minute multiplier!)
        for idx, line in enumerate(lines, start=1):
            if re.search(r"runs-on:\s*macos-", line):
                new_line = re.sub(r"macos-[a-zA-Z0-9._-]+", "ubuntu-latest", line)
                patched_lines = list(lines)
                patched_lines[idx - 1] = new_line
                patched_content = "\n".join(patched_lines) + "\n"
                usd, kwh, co2 = compute_impact(95.0, 48.0)

                findings.append(
                    Finding(
                        rule_id="CI-004",
                        category="ci",
                        severity="critical",
                        title="macOS CI runner costs 10x Linux runner minutes (`macos-*` -> `ubuntu-latest`)",
                        file_path=f.path,
                        line=idx,
                        evidence=line.strip(),
                        recommendation=(
                            "Unless building signed Apple/Xcode binaries, switch to `ubuntu-latest` to cut "
                            "GitHub Actions runner billing by 90%."
                        ),
                        monthly_usd_saved=usd,
                        monthly_kwh_saved=kwh,
                        monthly_co2_kg_saved=co2,
                        patch_diff=make_unified_diff(f.path, f.content, patched_content),
                        patched_snippet=new_line.strip(),
                        assumptions="GitHub Actions bills macOS runners at $0.08/min vs $0.008/min on Linux.",
                    )
                )
                break

    return findings
