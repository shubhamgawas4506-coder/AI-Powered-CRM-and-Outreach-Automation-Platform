"""
Field Normalizer for Scraper Payloads.
Standardizes messy text formats for experience, salary, and location.
Deterministic rule engine. Unparseable input safely returns None.
"""

import re
from typing import Optional, Tuple, Dict, Any

_NUMBER = r"(\d+(?:\.\d+)?)"
_UNIT = r"(years?|yrs?|months?|mths?|mos?\b)?"


def _to_years(number: str, unit: Optional[str]) -> float:
    value = float(number) / 12 if unit and unit.startswith("m") else float(number)
    return int(value) if value.is_integer() else value


_WORDS = "zero one two three four five six seven eight nine ten".split()
_WORD_NUMBER = rf"\b({'|'.join(_WORDS)})\b(?=\s*(?:\+|-|–|to\b|years?|yrs?|months?))"


def normalize_experience(raw_text: Optional[str]) -> Optional[Tuple[float, float]]:
    """
    Standardizes experience strings into (min_years, max_years).
    Months are converted to years; part years are kept (18 months -> 1.5).
    Returns None if input is unparseable.
    Never raises an exception.
    """
    if not raw_text or not isinstance(raw_text, str):
        return None

    cleaned = raw_text.strip().lower()

    if not cleaned:
        return None

    # "two years" -> "2 years"
    cleaned = re.sub(_WORD_NUMBER, lambda m: str(_WORDS.index(m[1])), cleaned)

    if "no experience" in cleaned:
        return 0, 0

    if "fresher" in cleaned:
        # "Fresher to 2 years" accepts freshers but goes up to 2 years.
        stated = re.findall(rf"{_NUMBER}\s*\+?\s*(years?|yrs?|months?|mths?|mos?\b)", cleaned)
        return 0, max((_to_years(*quantity) for quantity in stated), default=0)

    # "1 year 6 months" is a single quantity.
    cleaned = re.sub(
        r"(\d+)\s*(?:years?|yrs?)\s*(?:and\s*|,\s*)?(\d+)\s*(?:months?|mths?|mos?\b)",
        lambda m: f"{int(m[1]) + int(m[2]) / 12} years",
        cleaned,
    )

    range_match = re.search(
        rf"{_NUMBER}\s*{_UNIT}\s*(?:-|–|to)\s*{_NUMBER}\s*{_UNIT}",
        cleaned,
    )

    if range_match:
        low, low_unit, high, high_unit = range_match.groups()
        # In "12-18 months" the unit applies to both numbers.
        minimum = _to_years(low, low_unit or high_unit)
        maximum = _to_years(high, high_unit)
        return (minimum, maximum) if minimum <= maximum else None

    single_match = re.search(rf"{_NUMBER}\s*\+?\s*{_UNIT}", cleaned)

    if single_match and re.search(r"\b(?:up\s*to|less than)\b", cleaned[: single_match.start()]):
        return 0, _to_years(*single_match.groups())

    if single_match:
        value = _to_years(*single_match.groups())
        return value, value

    return None


def normalize_salary(
    raw_text: Optional[str],
) -> Optional[Dict[str, str]]:
    """
    Cleans salary formatting while preserving the original string.

    Returns:
        {
            "original": original_salary,
            "normalized": cleaned_salary
        }

    Returns None if input is empty or unparseable.
    """
    if not raw_text or not isinstance(raw_text, str):
        return None

    original = raw_text
    cleaned = raw_text.strip()

    if not cleaned:
        return None

    # Normalize whitespace.
    cleaned = re.sub(r"\s+", " ", cleaned)

    # Remove unnecessary spaces around separators.
    cleaned = re.sub(r"\s*-\s*", " - ", cleaned)
    cleaned = re.sub(r"\s*,\s*", ",", cleaned)

    # Normalize currency symbol spacing.
    cleaned = re.sub(r"₹\s+", "₹", cleaned)
    cleaned = re.sub(r"\$\s+", "$", cleaned)

    # Remove spaces between numbers and percentage signs.
    cleaned = re.sub(r"\s+%", "%", cleaned)

    # Ensure the input contains a numeric salary value.
    if not re.search(r"\d", cleaned):
        return None

    return {
        "original": original,
        "normalized": cleaned,
    }


def normalize_location(raw_text: Optional[str]) -> Optional[str]:
    """Cleans location names and identifies remote/hybrid tags."""

    if not raw_text or not isinstance(raw_text, str):
        return None

    cleaned = re.sub(r"\s+", " ", raw_text.strip())

    if not cleaned:
        return None

    # Detect work arrangement.
    remote_pattern = r"\b(remote|work from home|wfh)\b"
    hybrid_pattern = r"\bhybrid\b"

    is_remote = bool(re.search(remote_pattern, cleaned, re.IGNORECASE))
    is_hybrid = bool(re.search(hybrid_pattern, cleaned, re.IGNORECASE))

    # Remove work arrangement tags before formatting the location.
    cleaned = re.sub(remote_pattern, "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(hybrid_pattern, "", cleaned, flags=re.IGNORECASE)

    # Clean separators and whitespace.
    cleaned = re.sub(r"\s*[,|-]\s*", ", ", cleaned)
    cleaned = re.sub(r",\s*,+", ",", cleaned)
    cleaned = cleaned.strip(" ,-|")

    if not cleaned and not (is_remote or is_hybrid):
        return None

    cleaned = cleaned.title() if cleaned else ""

    # Append work arrangement information.
    if is_remote:
        cleaned = f"{cleaned} (Remote)" if cleaned else "Remote"
    elif is_hybrid:
        cleaned = f"{cleaned} (Hybrid)" if cleaned else "Hybrid"

    return cleaned