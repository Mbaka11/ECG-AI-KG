"""Is this photo of a paper ECG good enough to analyse? Interface: docs/contracts/analysis-v1.md, section 1."""

from .photo import check_photo
from .result import QualityResult
from .signals import check_signal

__all__ = ["QualityResult", "check_photo", "check_signal"]
