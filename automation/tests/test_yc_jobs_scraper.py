
"""
Unit tests for BE-82: YC Work at a Startup scraper.
Uses offline HTML fixtures; no network requests.
"""

import json
from pathlib import Path

from automation.scrapers.sources.yc_jobs import YCJobsScraper


FIXTURE_PATH = (
    Path(__file__).parent / "fixtures" / "yc_jobs_sample.html"
)


def create_scraper():
    return YCJobsScraper(
        source_id="yc_jobs",
        base_url="https://www.ycombinator.com/jobs",
    )


def create_job(url="/jobs/123"):
    return {
        "organization_name": "Test Startup",
        "title": "Software Engineer",
        "description": "Backend development",
        "experience": "2-4 years",
        "salary": "$80k-$120k",
        "location": "Bengaluru",
        "url": url,
    }


def create_html(data):
    return (
        '<script type="application/json">'
        + json.dumps(data)
        + "</script>"
    )


# Existing tests


def test_scraper_parses_fixture():
    """Fixture should produce valid job records."""
    html = FIXTURE_PATH.read_text(encoding="utf-8")

    results = create_scraper().parse(html)

    assert len(results) >= 2


def test_required_fields_are_present():
    """Every job should contain standardized fields."""
    html = FIXTURE_PATH.read_text(encoding="utf-8")

    results = create_scraper().parse(html)

    required_fields = [
        "organization_name",
        "title",
        "description",
        "experience_min",
        "experience_max",
        "salary_text",
        "location",
        "source_url",
        "source_name",
    ]

    for job in results:
        for field in required_fields:
            assert field in job


def test_source_name_is_yc_jobs():
    """All extracted jobs should use the correct source name."""
    html = FIXTURE_PATH.read_text(encoding="utf-8")

    results = create_scraper().parse(html)

    assert all(
        job["source_name"] == "yc_jobs"
        for job in results
    )


def test_source_urls_are_absolute():
    """Extracted job URLs should be absolute."""
    html = FIXTURE_PATH.read_text(encoding="utf-8")

    results = create_scraper().parse(html)

    for job in results:
        assert job["source_url"].startswith("https://")


def test_empty_html_returns_empty_list():
    """Empty HTML should not crash the scraper."""
    results = create_scraper().parse("")

    assert results == []


# Additional tests requested by team leader


def test_nested_json_jobs_are_extracted():
    """Jobs inside nested JSON should be extracted."""
    data = {
        "props": {
            "pageProps": {
                "jobs": [
                    create_job(),
                    create_job("/jobs/456"),
                ]
            }
        }
    }

    results = create_scraper().parse(create_html(data))

    assert len(results) == 2


def test_jobs_are_not_extracted_twice():
    """A jobs list should not be processed twice."""
    job = create_job()

    data = {
        "jobs": [job],
        "other": {
            "company": "Test Company",
        },
    }

    results = create_scraper().parse(create_html(data))

    assert len(results) == 1
    assert results[0]["title"] == "Software Engineer"


def test_missing_optional_fields():
    """Missing optional fields should not crash normalization."""
    data = {
        "jobs": [
            {
                "organization_name": "Test Startup",
                "title": "Developer",
                "url": "/jobs/123",
            }
        ]
    }

    results = create_scraper().parse(create_html(data))

    assert len(results) == 1

    job = results[0]

    assert job["organization_name"] == "Test Startup"
    assert job["title"] == "Developer"
    assert job["description"] is None
    assert job["salary_text"] is None
    assert job["location"] is None
    assert job["source_url"] == (
        "https://www.ycombinator.com/jobs/123"
    )


def test_malformed_json_is_ignored():
    """Malformed JSON should not crash the parser."""
    html = """
    <script type="application/json">
    {invalid json data}
    </script>
    """

    results = create_scraper().parse(html)

    assert results == []


def test_relative_job_url_becomes_absolute():
    """Relative job URLs should be converted to absolute URLs."""
    data = {
        "jobs": [
            create_job("/jobs/123"),
        ]
    }

    results = create_scraper().parse(create_html(data))

    assert results[0]["source_url"] == (
        "https://www.ycombinator.com/jobs/123"
    )


def test_absolute_job_url_remains_absolute():
    """Existing absolute URLs should remain unchanged."""
    data = {
        "jobs": [
            create_job(
                "https://www.ycombinator.com/jobs/123"
            ),
        ]
    }

    results = create_scraper().parse(create_html(data))

    assert results[0]["source_url"] == (
        "https://www.ycombinator.com/jobs/123"
    )


def test_inertia_data_page_extracts_jobs():
    html = (
        Path(__file__).parent
        / "fixtures"
        / "yc_jobs_inertia_sample.html"
    ).read_text(encoding="utf-8")

    results = create_scraper().parse(html)

    assert len(results) == 2
    assert results[0]["organization_name"] == "Acme AI"
    assert results[0]["title"] == "Junior Backend Developer"
    assert results[1]["organization_name"] == "Nova Technologies"


def test_inertia_jobs_are_not_extracted_twice():
    html = (
        Path(__file__).parent
        / "fixtures"
        / "yc_jobs_inertia_sample.html"
    ).read_text(encoding="utf-8")

    results = create_scraper().parse(html)

    urls = [job["source_url"] for job in results]

    assert len(urls) == len(set(urls))


def test_inertia_job_urls_are_absolute():
    html = (
        Path(__file__).parent
        / "fixtures"
        / "yc_jobs_inertia_sample.html"
    ).read_text(encoding="utf-8")

    results = create_scraper().parse(html)

    for job in results:
        assert job["source_url"].startswith("https://")
