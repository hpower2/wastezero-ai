"""Core scanning orchestrator and Markdown/JSON report generator for WasteZero AI."""

from __future__ import annotations

import datetime
import os
from collections import defaultdict

from .analyzers import run_all_analyzers
from .carbon import co2_equivalents, score_to_grade
from .github_fetcher import fetch_github_repo_files, is_interesting_path
from .logging_util import log
from .models import AuditReport, CategorySummary, FileInput, SEVERITY_WEIGHTS

SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".next", "target", "vendor"}
MAX_LOCAL_FILE_BYTES = 256 * 1024


def scan_files(
    files: list[FileInput],
    target: str = "custom-input",
    source_type: str = "custom",
    warnings: list[str] | None = None,
) -> AuditReport:
    """Analyze a list of FileInput objects and construct an AuditReport."""
    findings = run_all_analyzers(files)

    raw_score = sum(SEVERITY_WEIGHTS.get(f.severity, 3) for f in findings)
    waste_score = min(100, raw_score)
    grade = score_to_grade(waste_score)

    total_usd = round(sum(f.monthly_usd_saved for f in findings), 2)
    total_kwh = round(sum(f.monthly_kwh_saved for f in findings), 2)
    total_co2 = round(sum(f.monthly_co2_kg_saved for f in findings), 2)

    annual_usd = round(total_usd * 12.0, 2)
    annual_kwh = round(total_kwh * 12.0, 2)
    annual_co2 = round(total_co2 * 12.0, 2)
    trees, miles = co2_equivalents(annual_co2)

    cat_map: dict[str, list] = defaultdict(list)
    for f in findings:
        cat_map[f.category].append(f)

    categories: list[CategorySummary] = []
    for cat, items in sorted(cat_map.items(), key=lambda kv: -sum(i.monthly_usd_saved for i in kv[1])):
        categories.append(
            CategorySummary(
                category=cat,
                findings_count=len(items),
                monthly_usd_saved=round(sum(i.monthly_usd_saved for i in items), 2),
                monthly_kwh_saved=round(sum(i.monthly_kwh_saved for i in items), 2),
                monthly_co2_kg_saved=round(sum(i.monthly_co2_kg_saved for i in items), 2),
            )
        )

    combined_diff = "\n".join(f.patch_diff.rstrip() for f in findings if f.patch_diff.strip())
    if combined_diff:
        combined_diff += "\n"

    return AuditReport(
        target=target,
        source_type=source_type,
        scanned_at=datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        files_scanned=len(files),
        waste_score=waste_score,
        efficiency_grade=grade,
        total_monthly_usd_saved=total_usd,
        total_annual_usd_saved=annual_usd,
        total_monthly_kwh_saved=total_kwh,
        total_annual_kwh_saved=annual_kwh,
        total_monthly_co2_kg_saved=total_co2,
        total_annual_co2_kg_saved=annual_co2,
        equivalent_trees_yearly=trees,
        equivalent_miles_not_driven_yearly=miles,
        findings=findings,
        categories=categories,
        combined_patch_diff=combined_diff,
        warnings=list(warnings or []),
    )


def scan_local_directory(root_dir: str) -> AuditReport:
    """Walk a local directory and scan all relevant infra & LLM code files."""
    abs_root = os.path.abspath(root_dir)
    if not os.path.isdir(abs_root):
        raise FileNotFoundError(f"Directory not found: {abs_root}")

    log(f"Scanning local directory: {abs_root}")
    collected: list[FileInput] = []
    warnings: list[str] = []

    for dirpath, dirnames, filenames in os.walk(abs_root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fname in filenames:
            full_path = os.path.join(dirpath, fname)
            rel_path = os.path.relpath(full_path, abs_root).replace("\\", "/")
            # For local scans, include .py/.js/.ts files broadly as well as infra files
            low = rel_path.lower()
            is_code = low.endswith((".py", ".js", ".ts", ".jsx", ".tsx", ".yml", ".yaml", ".tf"))
            if not (is_code or is_interesting_path(rel_path)):
                continue
            try:
                if os.path.getsize(full_path) > MAX_LOCAL_FILE_BYTES:
                    continue
                with open(full_path, "r", encoding="utf-8", errors="ignore") as fh:
                    collected.append(FileInput(path=rel_path, content=fh.read()))
            except OSError as exc:
                warnings.append(f"Could not read {rel_path}: {exc}")

    log(f"Collected {len(collected)} candidate files from {abs_root}")
    return scan_files(collected, target=abs_root, source_type="local", warnings=warnings)


def scan_github_repo(url_or_slug: str) -> AuditReport:
    """Fetch and scan a public GitHub repository live via the GitHub API."""
    canonical, files, warnings = fetch_github_repo_files(url_or_slug)
    return scan_files(files, target=canonical, source_type="github", warnings=warnings)


def render_markdown_report(report: AuditReport) -> str:
    """Render an executive Markdown audit report suitable for PR comments or FinOps reviews."""
    lines = [
        f"# WasteZero AI Audit Report — `{report.target}`",
        "",
        f"- **Efficiency Grade:** `{report.efficiency_grade}` (Waste Score: `{report.waste_score}/100`)",
        f"- **Files Scanned:** `{report.files_scanned}`",
        f"- **Monthly Savings:** `${report.total_monthly_usd_saved:,.2f}/mo` (`${report.total_annual_usd_saved:,.2f}/yr`)",
        f"- **Energy Saved:** `{report.total_monthly_kwh_saved:,.1f} kWh/mo` (`{report.total_annual_kwh_saved:,.1f} kWh/yr`)",
        f"- **Carbon Prevented:** `{report.total_monthly_co2_kg_saved:,.1f} kg CO2e/mo` (`{report.total_annual_co2_kg_saved:,.1f} kg CO2e/yr`)",
        f"- **Real-World Equivalent:** ~`{report.equivalent_trees_yearly}` mature trees planted / `{report.equivalent_miles_not_driven_yearly:,.0f}` car miles avoided per year",
        "",
        "## Findings",
        "",
    ]
    if not report.findings:
        lines.append("No compute, cloud, CI, or LLM token waste detected. Great job!")
    else:
        for idx, f in enumerate(report.findings, start=1):
            lines.extend(
                [
                    f"### {idx}. [{f.severity.upper()}] {f.rule_id}: {f.title}",
                    f"- **File:** `{f.file_path}:{f.line}` (`{f.category}`)",
                    f"- **Estimated Impact:** `${f.monthly_usd_saved:,.2f}/mo` | `{f.monthly_kwh_saved:,.1f} kWh/mo` | `{f.monthly_co2_kg_saved:,.1f} kg CO2e/mo`",
                    f"- **Evidence:** `{f.evidence}`",
                    f"- **Recommendation:** {f.recommendation}",
                    "",
                ]
            )
            if f.patch_diff:
                lines.extend(["```diff", f.patch_diff.rstrip(), "```", ""])

    return "\n".join(lines)
