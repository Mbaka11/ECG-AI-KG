"""Triage complaint (short English free text) -> the symptom ticks of the app. Local rules, no online service.

Three states: 1 = mentioned, 0 = explicitly denied, NaN = not known. A symptom that is simply absent from the text is
NOT KNOWN: the nurse wrote the main complaint, not a checklist.
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

SYMPTOMS = {
    "chest_pain": r"chest\s*(?:wall\s*)?(?:pain|pressure|tightness|discomfort|heaviness|burning)|\bcp\b|\bangina\b",
    "dyspnoea": r"short(?:ness)?\s*of\s*breath|\bs\.?o\.?b\b|\bdoe\b|dyspn[eo]+a|(?:difficulty|trouble)\s*breathing"
                r"|(?:resp(?:iratory)?)\s*distress|breathless",
    "syncope": r"syncop|\bfaint|passed\s*out|loss\s*of\s*consciousness|\bloc\b|unresponsive\s*episode",
    "palpitations": r"palpitation|heart\s*racing|racing\s*heart",
    "weak_dizzy": r"\bweak|dizz|light\s*-?\s*headed|vertigo",
    "pain_equivalent": r"epigastric|upper\s*abd\w*\s*pain|\b(?:l|left)\s*(?:arm|shoulder)\s*pain|\barm\s*pain|\bjaw\s*pain",
}
# A diagnosis or a test result written as the "complaint" (often a transfer from another hospital). A feldsher would not
# have it, and it nearly gives the answer away, so these visits leave the main analysis.
GIVES_AWAY = re.compile(r"stemi\b|\bmi\b|myocardial|heart\s*attack|\bacs\b|\bcath\b|tropon?in|cardiac\s*arrest"
                        r"|(?:abn\w*|positive|\+)\s*(?:ekg|ecg|stress|enzymes)|(?:ekg|ecg)\s*(?:changes?|abn\w*)", re.I)
YES = {k: re.compile(p, re.I) for k, p in SYMPTOMS.items()}
_ANY = "(?:" + "|".join(SYMPTOMS.values()) + ")"
# "no cp", "denies cp/sob", "-loc". After a comma the denial stops: complaints are comma-separated.
DENIED = re.compile(r"(?:(?:\b(?:no|not|denies|denied|without|w/o|neg|negative)\b\s*(?:for\s+|any\s+)?)|(?<![\w\s])-|(?<=\s)-(?=\w)|^-)"
                    rf"{_ANY}(?:\s*(?:/|\bor\b|\band\b)\s*{_ANY})*", re.I)


def flags(text: str | None) -> dict[str, float]:
    """{symptom: 1, 0 or NaN}."""
    if not isinstance(text, str) or not text.strip():
        return dict.fromkeys(SYMPTOMS, np.nan)
    denied = " ; ".join(DENIED.findall(text))
    rest = DENIED.sub(" ", text)
    return {k: 1.0 if r.search(rest) else 0.0 if r.search(denied) else np.nan for k, r in YES.items()}


def flag_table(texts: pd.Series) -> pd.DataFrame:
    """Symptom columns plus `gives_away`. The text itself is not kept."""
    df = pd.DataFrame([flags(t) for t in texts], index=texts.index, columns=list(SYMPTOMS), dtype=float)
    df["gives_away"] = [isinstance(t, str) and bool(GIVES_AWAY.search(t)) for t in texts]
    return df
