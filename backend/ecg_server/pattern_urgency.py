"""DRAFT, PENDING CARDIOLOGIST REVIEW: which urgency a disease pattern above its threshold gives.

Not clinical guidance. Codes are the PTB-XL groups planned for the network (ADR 0005). Sources: the
draft table in docs/research/01-clinical-domain.md section 3, itself awaiting review
(docs/OPEN_QUESTIONS.md, C1). This is the only place where a pattern gets an urgency.
"""

from __future__ import annotations

REVIEW_STATUS = "draft, pending cardiologist review"

PATTERN_URGENCY: dict[str, str] = {
    # The PTB-XL label mixes recent and old infarction and the network cannot tell which. The draft table
    # gives red to STEMI, and ADR 0005 accepts over-triage rather than under-triage.
    "MI": "red",
    "STTC": "yellow",  # draft table: ST depression / T inversion without ST elevation
    "CD": "yellow",    # draft table: LBBB yellow, RBBB green; the group mixes both, so the higher one
    "HYP": "yellow",   # not in the draft table: lowest level that contract rule 2 allows
    "AFIB": "yellow",  # draft table: AF, new finding
}

# A code missing from the table is a finding nobody has rated: never green.
UNKNOWN_PATTERN = "yellow"


def pattern_urgency(code: str) -> str:
    return PATTERN_URGENCY.get(code, UNKNOWN_PATTERN)
