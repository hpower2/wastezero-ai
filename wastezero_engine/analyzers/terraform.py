"""Terraform (.tf) cloud compute, storage, and database waste analyzer."""

from __future__ import annotations

import re

from ..carbon import compute_impact
from ..diff_util import make_unified_diff
from ..models import FileInput, Finding

# Legacy / oversized AWS/GCP instance -> (recommended Graviton/right-sized, monthly USD saved, monthly kWh saved)
INSTANCE_UPGRADES = {
    "m5.4xlarge": ("m7g.2xlarge", 265.0, 310.0),
    "m5.2xlarge": ("m7g.xlarge", 132.0, 155.0),
    "m5.xlarge": ("m7g.large", 66.0, 78.0),
    "c5.2xlarge": ("c7g.xlarge", 118.0, 142.0),
    "c5.xlarge": ("c7g.large", 59.0, 71.0),
    "t3.2xlarge": ("t4g.xlarge", 112.0, 134.0),
    "t3.xlarge": ("t4g.large", 56.0, 68.0),
    "t3.large": ("t4g.medium", 29.0, 36.0),
    "db.m5.2xlarge": ("db.m7g.xlarge", 240.0, 220.0),
    "db.m5.xlarge": ("db.m7g.large", 120.0, 110.0),
    "db.m5.large": ("db.t4g.medium", 78.0, 74.0),
    "n1-standard-8": ("t2a-standard-4", 145.0, 175.0),
    "n1-standard-4": ("t2a-standard-2", 72.0, 88.0),
}


def analyze_terraform(files: list[FileInput]) -> list[Finding]:
    findings: list[Finding] = []
    for f in files:
        if not f.path.lower().endswith(".tf"):
            continue
        lines = f.content.splitlines()

        # Rule TF-001: Oversized / legacy x86 instance types -> ARM Graviton / right-sized
        for idx, line in enumerate(lines, start=1):
            m = re.search(r'(instance_type|instance_class|machine_type)\s*=\s*"([^"]+)"', line)
            if not m:
                continue
            key, val = m.group(1), m.group(2)
            if val in INSTANCE_UPGRADES:
                target, usd_est, kwh_est = INSTANCE_UPGRADES[val]
                new_line = line.replace(f'"{val}"', f'"{target}"', 1)
                patched_lines = list(lines)
                patched_lines[idx - 1] = new_line
                patched_content = "\n".join(patched_lines) + "\n"
                usd, kwh, co2 = compute_impact(usd_est, kwh_est)

                findings.append(
                    Finding(
                        rule_id="TF-001",
                        category="terraform",
                        severity="critical" if usd_est >= 120 else "high",
                        title=f"Legacy/oversized `{key} = \"{val}\"` burns excess compute & power",
                        file_path=f.path,
                        line=idx,
                        evidence=line.strip(),
                        recommendation=(
                            f"Migrate `{val}` to ARM64/right-sized `{target}` (up to 40% better price-performance "
                            "and up to 60% lower datacenter energy per vCPU)."
                        ),
                        monthly_usd_saved=usd,
                        monthly_kwh_saved=kwh,
                        monthly_co2_kg_saved=co2,
                        patch_diff=make_unified_diff(f.path, f.content, patched_content),
                        patched_snippet=new_line.strip(),
                        assumptions="Based on 730 hrs/month on-demand pricing & ARM Graviton power draw.",
                    )
                )

        # Rule TF-002: Legacy gp2 EBS volume -> gp3 (20% cheaper, higher baseline IOPS)
        for idx, line in enumerate(lines, start=1):
            if re.search(r'(volume_type|storage_type)\s*=\s*"gp2"', line):
                new_line = line.replace('"gp2"', '"gp3"', 1)
                patched_lines = list(lines)
                patched_lines[idx - 1] = new_line
                patched_content = "\n".join(patched_lines) + "\n"
                usd, kwh, co2 = compute_impact(24.0, 28.0)

                findings.append(
                    Finding(
                        rule_id="TF-002",
                        category="terraform",
                        severity="medium",
                        title="Legacy `gp2` EBS volume wastes 20% storage spend vs `gp3`",
                        file_path=f.path,
                        line=idx,
                        evidence=line.strip(),
                        recommendation=(
                            "Switch `gp2` to `gp3` for an instant 20% cost cut and 3,000 baseline IOPS "
                            "without over-provisioning disk GB just to get IOPS."
                        ),
                        monthly_usd_saved=usd,
                        monthly_kwh_saved=kwh,
                        monthly_co2_kg_saved=co2,
                        patch_diff=make_unified_diff(f.path, f.content, patched_content),
                        patched_snippet=new_line.strip(),
                        assumptions="Assumes ~1 TB of provisioned EBS volumes across staging & prod.",
                    )
                )
                break

        # Rule TF-003: S3 bucket without lifecycle expiration / Intelligent-Tiering
        if 'resource "aws_s3_bucket"' in f.content and "aws_s3_bucket_lifecycle_configuration" not in f.content:
            bucket_line = 1
            bucket_ref = "assets"
            for idx, line in enumerate(lines, start=1):
                m = re.search(r'resource\s+"aws_s3_bucket"\s+"([^"]+)"', line)
                if m:
                    bucket_line = idx
                    bucket_ref = m.group(1)
                    break
            lifecycle_block = (
                f'\nresource "aws_s3_bucket_lifecycle_configuration" "{bucket_ref}_lifecycle" {{\n'
                f"  bucket = aws_s3_bucket.{bucket_ref}.id\n"
                "  rule {\n"
                '    id     = "expire-incomplete-and-tier-cold-objects"\n'
                '    status = "Enabled"\n'
                "    abort_incomplete_multipart_upload {\n"
                "      days_after_initiation = 7\n"
                "    }\n"
                "    transition {\n"
                "      days          = 30\n"
                '      storage_class = "INTELLIGENT_TIERING"\n'
                "    }\n"
                "  }\n"
                "}\n"
            )
            patched_content = f.content.rstrip() + "\n" + lifecycle_block
            usd, kwh, co2 = compute_impact(42.0, 52.0)

            findings.append(
                Finding(
                    rule_id="TF-003",
                    category="terraform",
                    severity="medium",
                    title=f"S3 bucket `{bucket_ref}` has no lifecycle tiering or multipart abort policy",
                    file_path=f.path,
                    line=bucket_line,
                    evidence=f'resource "aws_s3_bucket" "{bucket_ref}" without lifecycle configuration',
                    recommendation=(
                        "Add an `aws_s3_bucket_lifecycle_configuration` to abort stale multipart uploads after 7 days "
                        "and transition cold objects to `INTELLIGENT_TIERING` after 30 days."
                    ),
                    monthly_usd_saved=usd,
                    monthly_kwh_saved=kwh,
                    monthly_co2_kg_saved=co2,
                    patch_diff=make_unified_diff(f.path, f.content, patched_content),
                    patched_snippet=lifecycle_block.strip(),
                    assumptions="Eliminates dark/cold storage & orphan multipart fragments (~2 TB active bucket).",
                )
            )

    return findings
