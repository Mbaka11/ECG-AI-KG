"""Final urgency. One pure function holding the safety rules of the contract (section 3).

Two tiers:
1. Nothing trustworthy to interpret -> grey, whatever the rest says. No red from an unusable signal
   either (same choice as ecg_rules.aggregate).
2. Otherwise the highest of rhythm and patterns. Green must be earned: one doubt anywhere turns green
   into grey. A doubt never hides a yellow or a red (over-triage is preferred, ADR 0005).
"""

from __future__ import annotations

from collections.abc import Iterable

from .pattern_urgency import pattern_urgency

LEADS = ("I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6")
_ORDER = {"green": 0, "yellow": 1, "red": 2}


def final_urgency(*, photo_verdict: str | None, signal_verdict: str | None, rhythm_urgency: str | None,
                  leads_read: Iterable[str], positive_patterns: Iterable[str], patterns_status: str,
                  failed_steps: Iterable[str]) -> str:
    """"red", "yellow", "green" or "grey".

    None means "this step gave no result". `positive_patterns`: codes above their threshold.
    `failed_steps`: names of the steps that raised an exception.
    """
    if photo_verdict not in ("good", "retake") or signal_verdict not in ("good", "retake"):
        return "grey"
    if rhythm_urgency not in _ORDER:
        return "grey"

    levels = [rhythm_urgency, *(pattern_urgency(c) for c in positive_patterns)]
    if any(x not in _ORDER for x in levels):
        return "grey"
    top = max(levels, key=_ORDER.__getitem__)
    if top != "green":
        return top

    earned = (photo_verdict == "good" and signal_verdict == "good"
              and set(LEADS) <= set(leads_read)
              and patterns_status in ("ok", "unavailable")  # "unavailable" is told to the user, rule 3
              and not list(failed_steps))
    return "green" if earned else "grey"
