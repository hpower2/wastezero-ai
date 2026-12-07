"""Analyzer registry for WasteZero AI."""

from __future__ import annotations

from ..models import FileInput, Finding
from .ci_actions import analyze_ci_actions
from .compose import analyze_compose
from .docker import analyze_docker
from .kubernetes import analyze_kubernetes
from .llm_tokens import analyze_llm_tokens
from .terraform import analyze_terraform

ALL_ANALYZERS = [
    analyze_docker,
    analyze_compose,
    analyze_kubernetes,
    analyze_terraform,
    analyze_ci_actions,
    analyze_llm_tokens,
]


def run_all_analyzers(files: list[FileInput]) -> list[Finding]:
    """Run every registered waste analyzer and return sorted findings."""
    findings: list[Finding] = []
    for fn in ALL_ANALYZERS:
        findings.extend(fn(files))
    sev_order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
    findings.sort(key=lambda f: (sev_order.get(f.severity, 9), -f.monthly_usd_saved, f.file_path, f.line))
    return findings
