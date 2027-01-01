import json

import pytest
import requests

from automation.scrapers import registry
from automation.scrapers.base import (
    AccessDeniedError,
    NetworkTimeoutError,
    RateLimitedError,
    SelectorNotFoundError,
)
from automation.scrapers.sources.workindia import WorkIndiaScraper, _experience


def scraper():
    return WorkIndiaScraper("workindia", "https://www.workindia.in")


def page(*jobs):
    return f'<script type="application/ld+json">{json.dumps({"@graph": list(jobs)})}</script>'


def job(**extra):
    return {
        "@type": "JobPosting",
        "title": "Data Entry Operator",
        "url": "/jobs/abc-123/",
        "hiringOrganization": {"name": "Acme"},
        "jobLocation": {"address": {"addressLocality": "pune"}},
        "baseSalary": {"currency": "INR", "value": {"minValue": 12000, "maxValue": 15000, "unitText": "MONTH"}},
        "experienceRequirements": {"monthsOfExperience": 6},
        **extra,
    }


def test_registered():
    assert registry._SCRAPER_CLASS_MAP["workindia"] is WorkIndiaScraper


def test_parse_matches_ingest_schema():
    [record] = scraper().parse(page(job()))
    assert {"company_name", "title", "source_identifier", "source_url"} <= record.keys()
    assert record["source_identifier"] == "abc-123"
    assert record["source_url"] == "https://www.workindia.in/jobs/abc-123/"
    assert record["location"] == "Pune"
    assert record["salary_text"] == "₹12000 - 15000 per month"
    assert record["experience_text"] == "6 months"
    assert all(isinstance(v, str) for v in record.values())

@pytest.mark.parametrize(
    "experience_text, expected_years",
    [
        ("6 months", 0.5),
        ("12 months", 1),
        ("13 months", 13 / 12),
        ("18 months", 1.5),
        ("24 months", 2),
        ("12-18 months", 1.5),
        ("6 months - 2 years", 2),
        ("1 year 6 months", 1.5),
        ("1.5 years", 1.5),
        ("1 year", 1),
        ("2 years", 2),
    ],
)
def test_experience_text_months_and_years(experience_text, expected_years):
    result = _experience(job(experienceRequirements=experience_text))

    assert result == (experience_text, pytest.approx(expected_years))


@pytest.mark.parametrize("months, kept", [(12, 1), (13, 0), (18, 0), (24, 0)])
def test_filters_jobs_requiring_more_than_one_year(months, kept):
    for requirement in ({"monthsOfExperience": months}, f"{months} months"):
        assert len(scraper().parse(page(job(experienceRequirements=requirement)))) == kept


def test_skips_senior_and_duplicates():
    senior = job(url="/jobs/x/", experienceRequirements="3 - 5 years")
    assert len(scraper().parse(page(job(), job(), senior))) == 1


def test_captcha_is_not_bypassed():
    with pytest.raises(AccessDeniedError):
        scraper().parse('<div class="g-recaptcha"></div>')


def test_missing_data_raises():
    with pytest.raises(SelectorNotFoundError):
        scraper().parse("<html></html>")


@pytest.mark.parametrize(
    "base_salary",
    [{"value": 15000, "unitText": "MONTH"}, {"value": {"value": 15000, "unitText": "MONTH"}}],
)
def test_single_value_salary(base_salary):
    [record] = scraper().parse(page(job(baseSalary=base_salary)))
    assert record["salary_text"] == "₹15000 per month"


def test_runs_through_registry(monkeypatch):
    class Response:
        status_code = 200

        def __init__(self, url):
            self.text = "" if url.endswith("robots.txt") else page(job())

        def raise_for_status(self):
            pass

    monkeypatch.setattr("requests.get", lambda url, **kwargs: Response(url))
    monkeypatch.setattr(WorkIndiaScraper, "human_delay", lambda self, *args: None)
    monkeypatch.setattr(
        registry,
        "fetch_enabled_sources",
        lambda conn: {"workindia": {"status": "healthy", "base_url": "https://www.workindia.in"}},
    )

    [record] = registry.run_scraper("workindia", conn=object())

    for field in ("title", "company_name", "location", "salary_text", "experience_text", "source_url"):
        assert record[field]


@pytest.mark.parametrize(
    "requirement, kept",
    [("more than 1 year", 0), ("over 12 months", 0), ("up to 2 years", 0), ("1+ years", 0), ("12+ months", 0),
     ("1 year or more", 0), ("1 year", 1), ("6+ months", 1),
     ("at least 1 year", 0), ("minimum 1 year", 0), ("min 1 year", 0), ("at least 12 months", 0),
     ("at least 6 months", 1), ("minimum 0 years", 1)],
)
def test_filters_experience_wording(requirement, kept):
    assert len(scraper().parse(page(job(experienceRequirements=requirement)))) == kept


def fake_site(monkeypatch, robots=(200, ""), listing=(200, "")):
    """Serves fake responses and returns the list of requested URLs."""
    requested = []

    def get(url, **kwargs):
        requested.append(url)
        result = robots if url.endswith("/robots.txt") else listing
        if isinstance(result, Exception):
            raise result
        response = requests.Response()
        response.status_code = result[0]
        response._content = result[1].encode()
        return response

    monkeypatch.setattr("requests.get", get)
    monkeypatch.setattr(WorkIndiaScraper, "human_delay", lambda self, *args: None)
    return requested


def test_robots_disallow_stops_before_listing_request(monkeypatch):
    requested = fake_site(monkeypatch, robots=(200, "User-agent: *\nDisallow: /"))
    with pytest.raises(AccessDeniedError):
        scraper().fetch("https://www.workindia.in")
    assert scraper().run() == []
    assert all(url.endswith("/robots.txt") for url in requested)


@pytest.mark.parametrize("blocked", ["robots", "listing"])
@pytest.mark.parametrize(
    "status, error", [(401, AccessDeniedError), (403, AccessDeniedError), (429, RateLimitedError)]
)
def test_blocking_status_stops_scraper(monkeypatch, blocked, status, error):
    requested = fake_site(monkeypatch, **{blocked: (status, "")})
    with pytest.raises(error):
        scraper().fetch("https://www.workindia.in")
    assert len(requested) == (1 if blocked == "robots" else 2)

    instance = scraper()
    assert instance.run() == []
    assert instance.is_rate_limited is (status == 429)


@pytest.mark.parametrize("slow", ["robots", "listing"])
def test_network_timeout_stops_scraper(monkeypatch, slow):
    requested = fake_site(monkeypatch, **{slow: requests.Timeout()})
    with pytest.raises(NetworkTimeoutError):
        scraper().fetch("https://www.workindia.in")
    assert len(requested) == (1 if slow == "robots" else 2)
    assert scraper().run() == []


def test_no_requests_after_rate_limit(monkeypatch):
    requested = fake_site(monkeypatch, listing=(429, ""))
    instance = scraper()
    instance.run()
    count = len(requested)
    assert instance.run() == []
    assert len(requested) == count


@pytest.mark.parametrize(
    "requirement, kept",
    [("12-18 months", 0), ("12\u201318 months", 0), ("1-2 years", 0), ("0-2 years", 0),
     ("6 months - 1 year", 1), ("0-12 months", 1),
     ("Fresher to 2 years", 0), ("Two years", 0), ("one to two years", 0), ("one year", 1)],
)
def test_filters_ranges_by_maximum(requirement, kept):
    assert len(scraper().parse(page(job(experienceRequirements=requirement)))) == kept
