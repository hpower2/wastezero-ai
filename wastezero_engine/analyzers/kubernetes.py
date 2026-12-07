"""Kubernetes YAML compute & autoscaling waste analyzer."""

from __future__ import annotations

import re

from ..carbon import compute_impact
from ..diff_util import make_unified_diff
from ..models import FileInput, Finding


def _is_k8s_manifest(f: FileInput) -> bool:
    low = f.path.lower()
    if not (low.endswith(".yml") or low.endswith(".yaml")):
        return False
    return "apiVersion:" in f.content and "kind:" in f.content


def analyze_kubernetes(files: list[FileInput]) -> list[Finding]:
    findings: list[Finding] = []
    has_hpa = any("HorizontalPodAutoscaler" in f.content for f in files)

    for f in files:
        if not _is_k8s_manifest(f):
            continue
        lines = f.content.splitlines()
        is_workload = bool(re.search(r"kind:\s*(Deployment|StatefulSet|DaemonSet|Job)", f.content))
        if not is_workload:
            continue

        # Rule K8S-001: Static high replicas without HorizontalPodAutoscaler
        for idx, line in enumerate(lines, start=1):
            m = re.match(r"^(\s*)replicas:\s*(\d+)\s*$", line)
            if m:
                indent, rep_str = m.group(1), m.group(2)
                replicas = int(rep_str)
                if replicas >= 4 and not has_hpa:
                    target_rep = max(2, replicas // 2)
                    patched_lines = list(lines)
                    patched_lines[idx - 1] = f"{indent}replicas: {target_rep}  # Right-sized baseline; pair with HPA"
                    hpa_snippet = (
                        "\n---\n"
                        "apiVersion: autoscaling/v2\n"
                        "kind: HorizontalPodAutoscaler\n"
                        "metadata:\n"
                        "  name: app-hpa\n"
                        "spec:\n"
                        "  minReplicas: 2\n"
                        f"  maxReplicas: {replicas}\n"
                        "  metrics:\n"
                        "    - type: Resource\n"
                        "      resource:\n"
                        "        name: cpu\n"
                        "        target:\n"
                        "          type: Utilization\n"
                        "          averageUtilization: 70\n"
                    )
                    patched_content = "\n".join(patched_lines) + hpa_snippet
                    saved_pods = replicas - target_rep
                    usd, kwh, co2 = compute_impact(saved_pods * 48.0, saved_pods * 74.0)

                    findings.append(
                        Finding(
                            rule_id="K8S-001",
                            category="kubernetes",
                            severity="critical",
                            title=f"Static `replicas: {replicas}` with no HorizontalPodAutoscaler (idle off-peak pods)",
                            file_path=f.path,
                            line=idx,
                            evidence=line.strip(),
                            recommendation=(
                                f"Lower static baseline to {target_rep} replicas and add an HPA (min: 2, max: {replicas}, "
                                "target CPU 70%) so off-peak hours don't burn idle cluster nodes."
                            ),
                            monthly_usd_saved=usd,
                            monthly_kwh_saved=kwh,
                            monthly_co2_kg_saved=co2,
                            patch_diff=make_unified_diff(f.path, f.content, patched_content),
                            patched_snippet=f"replicas: {target_rep} + HorizontalPodAutoscaler (2..{replicas})",
                            assumptions=f"Eliminates ~{saved_pods} idle pod-equivalents during 60% off-peak traffic.",
                        )
                    )
                break

        # Rule K8S-002: Missing resources.requests / limits
        if "containers:" in f.content and "resources:" not in f.content:
            target_idx = 1
            for idx, line in enumerate(lines, start=1):
                if re.search(r"^\s*image:\s*\S+", line):
                    target_idx = idx
                    break
            indent = re.match(r"^(\s*)", lines[target_idx - 1]).group(1)
            res_block = (
                f"{indent}resources:\n"
                f"{indent}  requests:\n"
                f"{indent}    cpu: \"250m\"\n"
                f"{indent}    memory: \"256Mi\"\n"
                f"{indent}  limits:\n"
                f"{indent}    cpu: \"1000m\"\n"
                f"{indent}    memory: \"512Mi\""
            )
            patched_lines = list(lines)
            patched_lines.insert(target_idx, res_block)
            patched_content = "\n".join(patched_lines) + "\n"
            usd, kwh, co2 = compute_impact(64.0, 96.0)

            findings.append(
                Finding(
                    rule_id="K8S-002",
                    category="kubernetes",
                    severity="high",
                    title="Kubernetes container missing `resources.requests` and `limits`",
                    file_path=f.path,
                    line=target_idx,
                    evidence="Container spec has no CPU/memory requests or limits.",
                    recommendation=(
                        "Declare explicit `requests` and `limits` so the scheduler packs pods densely "
                        "instead of triggering unnecessary node scale-outs."
                    ),
                    monthly_usd_saved=usd,
                    monthly_kwh_saved=kwh,
                    monthly_co2_kg_saved=co2,
                    patch_diff=make_unified_diff(f.path, f.content, patched_content),
                    patched_snippet=res_block,
                    assumptions="Improves cluster bin-packing by ~25% across a 3-node workload.",
                )
            )

        # Rule K8S-003: Over-provisioned CPU request (>= 2 cores / 2000m)
        for idx, line in enumerate(lines, start=1):
            m = re.match(r'^(\s*cpu:\s*["\']?)(\d+)(m?)(["\']?\s*)$', line)
            if not m:
                continue
            val = int(m.group(2))
            is_milli = m.group(3) == "m"
            milli = val if is_milli else val * 1000
            if milli >= 2000:
                new_milli = max(500, milli // 2)
                new_line = f'{m.group(1)}{new_milli}m{m.group(4)}'
                patched_lines = list(lines)
                patched_lines[idx - 1] = new_line
                patched_content = "\n".join(patched_lines) + "\n"
                saved_cores = (milli - new_milli) / 1000.0
                usd, kwh, co2 = compute_impact(saved_cores * 38.0, saved_cores * 62.0)

                findings.append(
                    Finding(
                        rule_id="K8S-003",
                        category="kubernetes",
                        severity="high",
                        title=f"Over-provisioned CPU allocation (`{val}{m.group(3)}` = {milli/1000:.1f} vCPU)",
                        file_path=f.path,
                        line=idx,
                        evidence=line.strip(),
                        recommendation=(
                            f"Right-size CPU request/limit from {milli}m to {new_milli}m based on typical web/API "
                            "P95 utilization (usually <35% of reserved cores)."
                        ),
                        monthly_usd_saved=usd,
                        monthly_kwh_saved=kwh,
                        monthly_co2_kg_saved=co2,
                        patch_diff=make_unified_diff(f.path, f.content, patched_content),
                        patched_snippet=new_line.strip(),
                        assumptions=f"Reclaims {saved_cores:.1f} reserved vCPU across cluster nodes.",
                    )
                )
                break

        # Rule K8S-004: imagePullPolicy: Always
        for idx, line in enumerate(lines, start=1):
            if re.search(r"imagePullPolicy:\s*Always", line):
                new_line = line.replace("Always", "IfNotPresent")
                patched_lines = list(lines)
                patched_lines[idx - 1] = new_line
                patched_content = "\n".join(patched_lines) + "\n"
                usd, kwh, co2 = compute_impact(12.0, 18.0)

                findings.append(
                    Finding(
                        rule_id="K8S-004",
                        category="kubernetes",
                        severity="low",
                        title="`imagePullPolicy: Always` causes redundant registry egress on every pod restart",
                        file_path=f.path,
                        line=idx,
                        evidence=line.strip(),
                        recommendation="Switch to `imagePullPolicy: IfNotPresent` with immutable image tags.",
                        monthly_usd_saved=usd,
                        monthly_kwh_saved=kwh,
                        monthly_co2_kg_saved=co2,
                        patch_diff=make_unified_diff(f.path, f.content, patched_content),
                        patched_snippet=new_line.strip(),
                        assumptions="Avoids repeated multi-hundred-MB image downloads on restarts/reschedules.",
                    )
                )
                break

    return findings
