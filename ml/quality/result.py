"""Result type and reason codes shared by both checks (docs/contracts/analysis-v1.md, section 1)."""

from __future__ import annotations

from dataclasses import dataclass, field

GOOD, RETAKE, REJECT = "good", "retake", "reject"

REASONS = ("no_page", "cut_off", "too_small", "blurry", "too_dark", "glare", "uneven_light", "folded",
           "upside_down", "leads_missing", "signal_implausible", "unsupported_layout")


@dataclass(frozen=True)
class QualityResult:
    verdict: str                                    # "good" | "retake" | "reject"
    reasons: list[str] = field(default_factory=list)  # most important first; empty when good
    metrics: dict[str, float] = field(default_factory=dict)
