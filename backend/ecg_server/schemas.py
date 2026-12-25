"""Answer models, exactly as in docs/contracts/analysis-v1.md section 2."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

DISCLAIMER = "Decision support only, not a diagnosis."

Urgency = Literal["red", "yellow", "green", "grey"]
Verdict = Literal["good", "retake", "reject"]
Reason = Literal["no_page", "cut_off", "too_small", "blurry", "too_dark", "glare", "uneven_light", "folded",
                 "upside_down", "leads_missing", "signal_implausible", "unsupported_layout"]
PatternsStatus = Literal["ok", "unavailable", "not_enough_leads"]
Step = Literal["photo_quality", "page", "digitise", "signal_quality", "rhythm", "patterns"]


class Model(BaseModel):
    # NaN and infinity are not JSON: refuse them here instead of sending an answer the app cannot read.
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, protected_namespaces=())


class Quality(Model):
    verdict: Verdict
    reasons: list[Reason]
    metrics: dict[str, float]


class RhythmFinding(Model):
    rule: str
    urgency: Urgency


class Rhythm(Model):
    heart_rate_bpm: float | None = Field(description="null when it cannot be measured")
    findings: list[RhythmFinding]


class Pattern(Model):
    code: str
    probability: float = Field(ge=0, le=1)
    above_threshold: bool


class Signals(Model):
    fs: int
    leads: dict[str, list[float]] = Field(description=(
        "mV. Only the leads that were read: a missing or unusable lead has no entry, and `leads_missing` is reported"))


class Crop(Model):
    corners: list[tuple[float, float]] = Field(
        min_length=4, max_length=4,
        description="Pixels of the upright (EXIF) photo, clockwise from the top-left of the grid as it is read")
    method: Literal["auto", "manual"]


class ModelVersions(Model):
    digitiser: str
    rules: str
    classifier: str


class Analysis(Model):
    id: str
    api_version: Literal["1"]
    status: Literal["done"]
    urgency: Urgency
    quality: Quality
    rhythm: Rhythm
    patterns: list[Pattern]
    patterns_status: PatternsStatus
    signals: Signals
    crop: Crop | None = Field(description="null when no page was found, or when the photo was rejected before the search")
    failed_steps: list[Step] = Field(description=(
        "Steps that crashed, in order. Not empty: the server failed, the photo may be fine. Never green"))
    model_versions: ModelVersions
    disclaimer: str = DISCLAIMER
    timings_ms: dict[str, float]


class ErrorBody(Model):
    code: str
    message: str


class Error(Model):
    error: ErrorBody


class PartHealth(Model):
    loaded: bool
    source: str = Field(description="which implementation is in use: real, replay (test mode, saved outputs), stub or none")
    version: str = ""
    detail: str = ""


class Health(Model):
    status: Literal["ready", "loading", "failed"]
    api_version: Literal["1"]
    parts: dict[str, PartHealth]
