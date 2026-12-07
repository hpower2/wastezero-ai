#!/usr/bin/env python3
"""WasteZero AI CLI — Scan local repos, public GitHub repos, or samples for compute & token waste.

Examples:
    python3 -u wastezero.py scan --sample ai-saas-monorepo
    python3 -u wastezero.py scan --dir . --format markdown
    python3 -u wastezero.py scan --github owner/repo --write-patch wastezero.patch
    python3 -u wastezero.py serve --port 8080
"""

from __future__ import annotations

import argparse
import json
import sys

from app import main as serve_main
from wastezero_engine.logging_util import log
from wastezero_engine.samples import get_sample, list_samples
from wastezero_engine.scanner import (
    render_markdown_report,
    scan_files,
    scan_github_repo,
    scan_local_directory,
)


def _print_text_summary(report) -> None:
    print("", flush=True)
    print("=" * 72, flush=True)
    print(f"  WASTEZERO AI AUDIT  |  Target: {report.target}", flush=True)
    print("=" * 72, flush=True)
    print(
        f"  Grade: {report.efficiency_grade}   Waste Score: {report.waste_score}/100   "
        f"Files Scanned: {report.files_scanned}   Findings: {len(report.findings)}",
        flush=True,
    )
    print(
        f"  Monthly Savings: ${report.total_monthly_usd_saved:,.2f}/mo "
        f"(${report.total_annual_usd_saved:,.2f}/yr)",
        flush=True,
    )
    print(
        f"  Energy & Carbon: {report.total_monthly_kwh_saved:,.1f} kWh/mo  |  "
        f"{report.total_monthly_co2_kg_saved:,.1f} kg CO2e/mo "
        f"(~{report.equivalent_trees_yearly} trees/yr)",
        flush=True,
    )
    print("-" * 72, flush=True)
    if not report.findings:
        print("  No waste patterns detected! Clean GreenOps baseline.", flush=True)
    else:
        for idx, f in enumerate(report.findings, start=1):
            print(
                f"  {idx:2d}. [{f.severity.upper():8s}] {f.rule_id:11s} {f.file_path}:{f.line} "
                f"-> ${f.monthly_usd_saved:,.2f}/mo | {f.monthly_co2_kg_saved:,.1f} kg CO2e",
                flush=True,
            )
            print(f"      {f.title}", flush=True)
    print("=" * 72, flush=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="wastezero",
        description="WasteZero AI — Autonomous Compute, Cloud, & Token-Waste Auditor",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    scan_p = sub.add_parser("scan", help="Scan a local directory, public GitHub repo, or built-in sample")
    src = scan_p.add_mutually_exclusive_group(required=True)
    src.add_argument("--dir", help="Local directory path to scan")
    src.add_argument("--github", help="Public GitHub repo URL or owner/repo slug")
    src.add_argument("--sample", help="Built-in sample ID (see `wastezero.py samples`)")
    scan_p.add_argument(
        "--format",
        choices=("text", "json", "markdown"),
        default="text",
        help="Output format (default: text)",
    )
    scan_p.add_argument("--write-patch", help="Write combined unified diff patch to this file")

    sub.add_parser("samples", help="List built-in demo repositories")

    serve_p = sub.add_parser("serve", help="Launch the dark-mode interactive web dashboard")
    serve_p.add_argument("--host", default="127.0.0.1")
    serve_p.add_argument("--port", type=int, default=8080)

    args = parser.parse_args(argv)

    if args.command == "samples":
        for s in list_samples():
            print(f"- {s['id']}: {s['name']} ({s['file_count']} files)", flush=True)
            print(f"  {s['description']}", flush=True)
        return 0

    if args.command == "serve":
        return serve_main(["--host", args.host, "--port", str(args.port)])

    if args.command == "scan":
        if args.dir:
            report = scan_local_directory(args.dir)
        elif args.github:
            report = scan_github_repo(args.github)
        else:
            sample = get_sample(args.sample)
            log(f"Running audit on built-in sample: {sample['name']}")
            report = scan_files(sample["files"], target=sample["name"], source_type="sample")

        if args.write_patch:
            with open(args.write_patch, "w", encoding="utf-8") as fh:
                fh.write(report.combined_patch_diff)
            log(f"Wrote unified diff patch ({len(report.combined_patch_diff)} bytes) to {args.write_patch}")

        if args.format == "json":
            print(json.dumps(report.to_dict(), indent=2), flush=True)
        elif args.format == "markdown":
            print(render_markdown_report(report), flush=True)
        else:
            _print_text_summary(report)
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
