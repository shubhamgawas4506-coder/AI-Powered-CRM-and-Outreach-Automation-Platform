
"""
Unit tests for BE-82: YC Work at a Startup scraper.
Uses an offline HTML fixture; no network requests.
"""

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


def test_scraper_parses_fixture():
    """Fixture should produce valid job records."""
    html = FIXTURE_PATH.read_text(encoding="utf-8")

    scraper = create_scraper()
    results = scraper.parse(html)

    assert len(results) >= 2


def test_required_fields_are_present():
    """Every job should contain the required standardized fields."""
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

    assert all(job["source_name"] == "yc_jobs" for job in results)


def test_source_urls_are_absolute():
    """Extracted job URLs should be absolute URLs."""
    html = FIXTURE_PATH.read_text(encoding="utf-8")

    results = create_scraper().parse(html)

    for job in results:
        assert job["source_url"].startswith("https://")


def test_empty_html_returns_empty_list():
    """Empty HTML should not crash the scraper."""
    results = create_scraper().parse("")

    assert results == []
