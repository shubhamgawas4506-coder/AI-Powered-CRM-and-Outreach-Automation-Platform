
from pathlib import Path

from automation.scrapers.sources.foundit import FounditScraper


FIXTURE_PATH = (
    Path(__file__).parent
    / "fixtures"
    / "foundit_sample.html"
)

DETAIL_HTML = """
<html>
<body>
    <div id="descriptionContent">
        <ul>
            <li>Partner with Sales, Product, and Legal teams.</li>
            <li>Develop pricing models and scenario analyses.</li>
            <li>Evaluate deal economics and margin analysis.</li>
            <li>Provide recommendations on pricing strategies.</li>
        </ul>
    </div>

    <div id="moreInfoSection">
        <div>Experience: Fresher</div>
        <div>Salary: Not Disclosed</div>
    </div>
</body>
</html>
"""


class OfflineFounditScraper(FounditScraper):
    """Test scraper that uses local HTML instead of making network requests."""

    def fetch(self, url):
        return DETAIL_HTML


def test_parse_listing_and_details():
    listing_html = FIXTURE_PATH.read_text(encoding="utf-8")

    scraper = OfflineFounditScraper(
        base_url="https://www.foundit.in"
    )

    jobs = scraper.parse(listing_html)

    assert len(jobs) == 1

    job = jobs[0]

    assert job["title"] == "CA Fresher"
    assert job["organization_name"] == "Infosys"
    assert job["location"] == "Bengaluru, India"

    assert job["experience_min"] == 0
    assert job["experience_max"] == 0

    assert job["salary_text"] == "Not Disclosed"

    assert "Partner with Sales" in job["description"]
    assert "pricing models" in job["description"]

    assert (
        job["source_url"]
        == "https://www.foundit.in/job/ca-fresher-infosys-bengaluru-bangalore-70505135"
    )
    assert job["source_name"] == "foundit"


def test_fixture_file_exists():
    assert FIXTURE_PATH.exists()
