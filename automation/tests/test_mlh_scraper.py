from pathlib import Path

from fastapi.testclient import TestClient

from automation.scrapers.base import BaseScraper
from automation.scrapers.registry import _SCRAPER_CLASS_MAP
from automation.scrapers.sources.mlh import MLHScraper


FIXTURE = Path(__file__).parent / "fixtures" / "mlh_sample.html"


def test_mlh_scraper_subclasses_base_and_is_registered():
    assert issubclass(MLHScraper, BaseScraper)
    assert _SCRAPER_CLASS_MAP["mlh"] is MLHScraper


def test_parse_mlh_fixture():
    scraper = MLHScraper()
    results = scraper.parse(FIXTURE.read_text(encoding="utf-8"))

    assert len(results) == 48
    first = results[0]
    assert first["organization_name"] == "Major League Hacking"
    assert first["title"] == "BrébeufHx 10.0"
    assert first["description"]
    assert first["event_location"] == "Montreal, Quebec"
    assert first["event_start_date"] == "2027-01-08"
    assert first["event_end_date"] == "2027-01-09"
    assert first["source_url"] == "https://www.mlh.com/events/brebeufhx-10-0"
    assert first["opportunity_type"] == "hackathon"
    assert first["source_name"] == "mlh"


def test_mlh_scraper_defaults_to_official_2027_page():
    scraper = MLHScraper()
    assert scraper.base_url == "https://www.mlh.com/seasons/2027/events"


def test_application_startup_registers_mlh_scraper():
    from backend.app.main import app

    original = _SCRAPER_CLASS_MAP["mlh"]
    _SCRAPER_CLASS_MAP["mlh"] = None
    try:
        with TestClient(app):
            assert _SCRAPER_CLASS_MAP["mlh"] is MLHScraper
    finally:
        _SCRAPER_CLASS_MAP["mlh"] = original


def test_parse_uses_base_url_for_relative_links():
    scraper = MLHScraper(base_url="https://example.com/mlh")
    html = """
    <div class="event">
      <a href="/events/test"><h3 class="event-name">Test Hack</h3></a>
      <time datetime="2027-09-20">September 20, 2027</time>
      <p class="event-hackathon-location">Remote</p>
    </div>
    """
    result = scraper.parse(html)

    assert result[0]["source_url"] == "https://example.com/events/test"
    assert result[0]["event_start_date"] == "2027-09-20"
    assert result[0]["event_end_date"] == "2027-09-20"
