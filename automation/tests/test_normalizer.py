import pytest

from automation.scrapers.normalizer import normalize_experience


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Fresher", (0, 0)),
        ("No experience required", (0, 0)),
        ("0-2 yrs", (0, 2)),
        ("2 years", (2, 2)),
        ("6 months", (0.5, 0.5)),
        ("13 months", (13 / 12, 13 / 12)),
        ("18 months", (1.5, 1.5)),
        ("24 months", (2, 2)),
        ("12-18 months", (1, 1.5)),
        ("6 months to 2 years", (0.5, 2)),
        ("1 year 6 months", (1.5, 1.5)),
        ("1.5 years", (1.5, 1.5)),
        ("6 mos", (0.5, 0.5)),
        ("Fresher to 2 years", (0, 2)),
        ("Fresher or 6 months", (0, 0.5)),
        ("12th pass fresher", (0, 0)),
        ("two years", (2, 2)),
        ("one to two years", (1, 2)),
        ("1 yr 6 mths", (1.5, 1.5)),
        ("up to 2 years", (0, 2)),
        ("upto 18 months", (0, 1.5)),
        ("less than 1 year", (0, 1)),
    ],
)
def test_normalize_experience(text, expected):
    assert normalize_experience(text) == pytest.approx(expected)


@pytest.mark.parametrize("text", [None, "", "not specified", "5-2 years"])
def test_normalize_experience_unparseable(text):
    assert normalize_experience(text) is None
