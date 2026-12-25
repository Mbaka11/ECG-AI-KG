import pytest

pytest.importorskip("wfdb")
from digitise.score_variants import triage, verdict  # noqa: E402


@pytest.mark.parametrize("image,truth,want", [
    ("GREEN", "RED", "UNDER"), ("YELLOW", "RED", "UNDER"), ("RED", "GREEN", "over"),
    ("GREEN", "GREEN", "same"), ("GREY", "RED", "grey"), ("GREEN", "GREY", "truth_grey")])
def test_verdict(image, truth, want):
    assert verdict(image, truth) == want


def test_missing_lead_is_grey_never_green():
    assert triage(None)[0] == "GREY"
