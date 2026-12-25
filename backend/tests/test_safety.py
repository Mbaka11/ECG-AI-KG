"""Contract section 3: what may and may not give green."""

from itertools import product

import pytest
from ecg_server.pattern_urgency import PATTERN_URGENCY, pattern_urgency
from ecg_server.safety import LEADS, final_urgency

GOOD = dict(photo_verdict="good", signal_verdict="good", rhythm_urgency="green", leads_read=LEADS,
            positive_patterns=[], patterns_status="ok", failed_steps=[])


def test_green_when_everything_is_fine():
    assert final_urgency(**GOOD) == "green"


def test_green_is_allowed_without_the_classifier():
    """The answer carries patterns_status = "unavailable", so the app can say what was not checked."""
    assert final_urgency(**{**GOOD, "patterns_status": "unavailable"}) == "green"


@pytest.mark.parametrize("doubt", [
    {"photo_verdict": "retake"}, {"photo_verdict": "reject"}, {"photo_verdict": None}, {"photo_verdict": "other"},
    {"signal_verdict": "retake"}, {"signal_verdict": "reject"}, {"signal_verdict": None},
    {"rhythm_urgency": None}, {"rhythm_urgency": "grey"}, {"rhythm_urgency": "GREEN"},
    {"leads_read": ()}, {"leads_read": ("II",)}, *({"leads_read": [x for x in LEADS if x != k]} for k in LEADS),
    {"patterns_status": "not_enough_leads"}, {"patterns_status": "other"},
    {"failed_steps": ["patterns"]}, {"failed_steps": iter(["photo_quality"])},
])
def test_one_doubt_turns_green_into_grey(doubt):
    assert final_urgency(**{**GOOD, **doubt}) == "grey"


@pytest.mark.parametrize("code", [*PATTERN_URGENCY, "SOMETHING_NEW", ""])
def test_a_positive_pattern_is_never_green(code):
    assert pattern_urgency(code) in ("yellow", "red")
    assert final_urgency(**{**GOOD, "positive_patterns": [code]}) == pattern_urgency(code)


def test_infarction_pattern_is_never_red():
    """Recent and old infarction look the same to the network, and it is weak on photos."""
    assert pattern_urgency("MI") == "yellow"


def test_a_bad_table_entry_cannot_give_green(monkeypatch):
    monkeypatch.setitem(PATTERN_URGENCY, "MI", "none")
    assert final_urgency(**{**GOOD, "positive_patterns": ["MI"]}) == "grey"


@pytest.mark.parametrize("doubt", [{"photo_verdict": "retake"}, {"signal_verdict": "retake"}, {"leads_read": ("II",)},
                                   {"failed_steps": ["patterns"]}, {"patterns_status": "unavailable"}])
def test_a_doubt_does_not_hide_an_alarm(doubt):
    assert final_urgency(**{**GOOD, "rhythm_urgency": "red", **doubt}) == "red"
    assert final_urgency(**{**GOOD, "positive_patterns": ["MI"], **doubt}) == pattern_urgency("MI")


def test_every_combination():
    """Exhaustive: highest wins, unusable is grey, and green only in the one clean case."""
    order = ["green", "yellow", "red"]
    for photo, signal, rhythm, leads, pos, status, failed in product(
            ("good", "retake", "reject", None), ("good", "retake", "reject", None),
            ("green", "yellow", "red", "grey", None), (LEADS, LEADS[:11], ()), ([], ["CD"], ["MI", "CD"]),
            ("ok", "unavailable", "not_enough_leads"), ([], ["x"])):
        out = final_urgency(photo_verdict=photo, signal_verdict=signal, rhythm_urgency=rhythm, leads_read=leads,
                            positive_patterns=pos, patterns_status=status, failed_steps=failed)
        if {photo, signal} & {"reject", None} or rhythm in ("grey", None):
            assert out == "grey"
            continue
        top = max([rhythm, *map(pattern_urgency, pos)], key=order.index)
        clean = photo == signal == "good" and leads == LEADS and status != "not_enough_leads" and not failed
        assert out == (top if top != "green" or clean else "grey")
