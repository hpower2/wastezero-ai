"""Data models for WasteZero AI audit findings, patches, and reports."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


SEVERITY_WEIGHTS = {
    "critical": 18,
    "high": 12,
    "medium": 6,
    "low": 3,
}


@dataclass
class FileInput:
    """A single repository file to be analyzed."""

    path: str
    content: str


@dataclass
class Finding:
    """A concrete compute, cloud, CI, or LLM token waste finding with a patch."""

    rule_id: str
    category: str  # docker | compose | kubernetes | terraform | ci | llm
    severity: str  # critical | high | medium | low
    title: str
    file_path: str
    line: int
    evidence: str
    recommendation: str
    monthly_usd_saved: float
    monthly_kwh_saved: float
    monthly_co2_kg_saved: float
    patch_diff: str = ""
    patched_snippet: str = ""
    assumptions: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CategorySummary:
    """Aggregated waste savings for a single infrastructure/code category."""

    category: str
    findings_count: int
    monthly_usd_saved: float
    monthly_kwh_saved: float
    monthly_co2_kg_saved: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class AuditReport:
    """Complete WasteZero AI audit result."""

    target: str
    source_type: str  # local | github | sample | custom
    scanned_at: str
    files_scanned: int
    waste_score: int  # 0 (clean) to 100 (severe waste)
    efficiency_grade: str  # A+ .. F
    total_monthly_usd_saved: float
    total_annual_usd_saved: float
    total_monthly_kwh_saved: float
    total_annual_kwh_saved: float
    total_monthly_co2_kg_saved: float
    total_annual_co2_kg_saved: float
    equivalent_trees_yearly: float
    equivalent_miles_not_driven_yearly: float
    findings: list[Finding] = field(default_factory=list)
    categories: list[CategorySummary] = field(default_factory=list)
    combined_patch_diff: str = ""
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "target": self.target,
            "source_type": self.source_type,
            "scanned_at": self.scanned_at,
            "files_scanned": self.files_scanned,
            "waste_score": self.waste_score,
            "efficiency_grade": self.efficiency_grade,
            "total_monthly_usd_saved": self.total_monthly_usd_saved,
            "total_annual_usd_saved": self.total_annual_usd_saved,
            "total_monthly_kwh_saved": self.total_monthly_kwh_saved,
            "total_annual_kwh_saved": self.total_annual_kwh_saved,
            "total_monthly_co2_kg_saved": self.total_monthly_co2_kg_saved,
            "total_annual_co2_kg_saved": self.total_annual_co2_kg_saved,
            "equivalent_trees_yearly": self.equivalent_trees_yearly,
            "equivalent_miles_not_driven_yearly": self.equivalent_miles_not_driven_yearly,
            "findings": [f.to_dict() for f in self.findings],
            "categories": [c.to_dict() for c in self.categories],
            "combined_patch_diff": self.combined_patch_diff,
            "warnings": list(self.warnings),
        }
