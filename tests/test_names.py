import pytest

from common.names import normalize_horse_name


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Sovereignty (KY)", "sovereignty"),
        ("Sovereignty", "sovereignty"),
        ("SOVEREIGNTY", "sovereignty"),
        ("  Sovereignty  (KY) ", "sovereignty"),
        ("City of Troy (IRE)", "city of troy"),
        ("Mage's Dream", "mages dream"),
        ("Mage\u2019s Dream", "mages dream"),
        ("Mages Dream", "mages dream"),
        ("Café Racer", "cafe racer"),
        ("Hit-and-Run", "hit and run"),
        ("Mr. Big Shot", "mr big shot"),
    ],
)
def test_normalize_horse_name(raw, expected):
    assert normalize_horse_name(raw) == expected


def test_parenthesis_in_middle_is_kept():
    # Only a trailing 2-3 letter suffix is a foaling place.
    assert normalize_horse_name("Run (Fast) Home") == "run fast home"
