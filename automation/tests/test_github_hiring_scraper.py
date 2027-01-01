"""Offline unit tests for GitHub hiring scraper (BE-90)."""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import requests

from automation.scrapers.base import (
    BaseScraper,
    RateLimitedError,
    AccessDeniedError,
    NetworkTimeoutError,
    SelectorNotFoundError,
)
from automation.scrapers.registry import (
    is_source_approved,
    get_scraper_class,
)
from automation.scrapers.sources.github_hiring import (
    GitHubHiringScraper,
)


@pytest.fixture
def scraper():
    return GitHubHiringScraper(
        source_id="github_hiring",
        base_url="https://github.com/example/hiring",
    )


@pytest.fixture
def sample_html():
    fixture_path = (
        Path(__file__).parent
        / "fixtures"
        / "github_hiring_sample.html"
    )
    return fixture_path.read_text(encoding="utf-8")


def test_scraper_inheritance(scraper):
    assert isinstance(scraper, BaseScraper)


def test_parse_job_count(scraper, sample_html):
    results = scraper.parse(sample_html)
    assert len(results) == 3


def test_extract_job_fields(scraper, sample_html):
    results = scraper.parse(sample_html)

    assert results[0] == {
        "organization_name": "Tech Solutions",
        "title": "Software Developer",
        "description": (
            "Develop and maintain software applications."
        ),
        "experience_min": 0,
        "experience_max": 2,
        "location": "Bengaluru",
        "source_url": "https://example.com/jobs/1",
        "source_name": "github_hiring",
    }


def test_fresher_experience(scraper, sample_html):
    results = scraper.parse(sample_html)

    assert results[1]["experience_min"] == 0
    assert results[1]["experience_max"] == 0


def test_experienced_job(scraper, sample_html):
    results = scraper.parse(sample_html)

    assert results[2]["experience_min"] == 2
    assert results[2]["experience_max"] == 4
    assert results[2]["location"] == "Remote"


def test_source_name(scraper, sample_html):
    results = scraper.parse(sample_html)

    assert all(
        job["source_name"] == "github_hiring"
        for job in results
    )


def test_registry_approval():
    assert is_source_approved("github_hiring")


def test_registry_class():
    conn = MagicMock()
    cursor = conn.cursor.return_value.__enter__.return_value

    cursor.fetchall.return_value = [
        (
            "github_hiring",
            "GitHub Hiring",
            "https://github.com/example/hiring",
            True,
            "healthy",
        )
    ]

    assert get_scraper_class(
        "github_hiring", conn=conn
    ) is GitHubHiringScraper


def test_invalid_html(scraper):
    with pytest.raises(SelectorNotFoundError):
        scraper.parse("<html><body>No jobs</body></html>")


def test_fetch_success(scraper, sample_html):
    with patch("requests.Session.get") as mock_get:
        response = MagicMock()
        response.status_code = 200
        response.headers = {}
        response.text = sample_html
        mock_get.return_value = response

        assert scraper.fetch(scraper.base_url) == sample_html
        assert mock_get.call_count == 1


def test_rate_limit_error(scraper):
    with patch("requests.Session.get") as mock_get:
        response = MagicMock()
        response.status_code = 429
        response.headers = {}
        mock_get.return_value = response

        with pytest.raises(RateLimitedError):
            scraper.fetch(scraper.base_url)


def test_access_denied(scraper):
    with patch("requests.Session.get") as mock_get:
        response = MagicMock()
        response.status_code = 403
        response.headers = {}
        mock_get.return_value = response

        with pytest.raises(AccessDeniedError):
            scraper.fetch(scraper.base_url)


def test_network_timeout(scraper):
    with patch("requests.Session.get") as mock_get:
        mock_get.side_effect = requests.exceptions.Timeout

        with pytest.raises(NetworkTimeoutError):
            scraper.fetch(scraper.base_url)


def test_non_github_url(scraper):
    with patch("requests.Session.get") as mock_get:
        with pytest.raises(AccessDeniedError):
            scraper.fetch("https://example.com/jobs")

        mock_get.assert_not_called()


def test_offline_run(scraper, sample_html):
    with patch.object(scraper, "human_delay"):
        with patch.object(
            scraper, "fetch", return_value=sample_html
        ):
            results = scraper.run()

    assert len(results) == 3


def test_rate_limit_halts_scraper(scraper):
    with patch.object(scraper, "human_delay"):
        with patch.object(
            scraper, "fetch", side_effect=RateLimitedError
        ) as mock_fetch:
            assert scraper.run() == []
            assert scraper.is_rate_limited is True
            assert scraper.run() == []
            assert mock_fetch.call_count == 1


# ---------------------------------------------------------
# Experience parsing tests - PR #7 review
# ---------------------------------------------------------


@pytest.mark.parametrize(
    "text, expected",
    [
        ("1+ years", (1, None)),
        ("2 years of experience", (2, 2)),
        ("", (None, None)),
        ("   ", (None, None)),
        ("Not specified", (None, None)),
        ("N/A", (None, None)),
        (None, (None, None)),
        ("Fresher", (0, 0)),
        ("0-2 years", (0, 2)),
        ("2 to 4 years", (2, 4)),
        ("5-2 years", (None, None)),
        ("6 months", (None, None)),
        ("Level 2", (None, None)),
    ],
)
def test_experience_parsing_formats(scraper, text, expected):
    assert scraper.extract_experience(text) == expected


# ---------------------------------------------------------
# Repository URL validation tests - PR #7 review
# ---------------------------------------------------------


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com",
        "https://github.com/",
        "https://github.com/example",
        "http://github.com/example/hiring",
        "https://github.com/example/hiring/issues",
        "https://github.com/example/hiring?tab=readme",
    ],
)
def test_invalid_repository_urls(scraper, url):
    with patch("requests.Session.get") as mock_get:
        with pytest.raises(AccessDeniedError):
            scraper.fetch(url)

        mock_get.assert_not_called()


# ---------------------------------------------------------
# Raw README fetching regression test
# ---------------------------------------------------------


def test_fetch_uses_raw_readme_url(scraper, sample_html):
    with patch("requests.Session.get") as mock_get:
        response = MagicMock()
        response.status_code = 200
        response.headers = {}
        response.text = sample_html
        mock_get.return_value = response

        assert scraper.fetch(scraper.base_url) == sample_html

        assert mock_get.call_args.args[0] == (
            "https://raw.githubusercontent.com/"
            "example/hiring/HEAD/README.md"
        )

        assert mock_get.call_count == 1

        assert (
            mock_get.call_args.kwargs["allow_redirects"]
            is False
        )


# ---------------------------------------------------------
# Repeated company name regression test
# ---------------------------------------------------------


def test_repeated_company_name(scraper):
    html = """
    <table>
        <tr>
            <th>Company</th>
            <th>Role</th>
            <th>Location</th>
        </tr>
        <tr>
            <td>Example Company</td>
            <td>Software Engineer</td>
            <td>Bengaluru</td>
        </tr>
        <tr>
            <td>↳</td>
            <td>Backend Developer</td>
            <td>Remote</td>
        </tr>
    </table>
    """

    jobs = scraper.parse(html)

    assert len(jobs) == 2

    assert (
        jobs[0]["organization_name"]
        == "Example Company"
    )

    assert (
        jobs[1]["organization_name"]
        == "Example Company"
    )

    assert jobs[1]["title"] == "Backend Developer"
    assert jobs[1]["location"] == "Remote"


# ---------------------------------------------------------
# Closed job filtering regression test
# ---------------------------------------------------------


def test_closed_jobs_are_skipped(scraper):
    html = """
    <table>
        <tr>
            <th>Company</th>
            <th>Role</th>
            <th>Application</th>
        </tr>
        <tr>
            <td>Example Company</td>
            <td>Software Engineer</td>
            <td>
                <a href="https://example.com/apply">
                    Apply
                </a>
            </td>
        </tr>
        <tr>
            <td>Another Company</td>
            <td>Backend Developer</td>
            <td>🔒</td>
        </tr>
    </table>
    """

    jobs = scraper.parse(html)

    assert len(jobs) == 1

    assert (
        jobs[0]["organization_name"]
        == "Example Company"
    )

    assert (
        jobs[0]["source_url"]
        == "https://example.com/apply"
    )
    # ---------------------------------------------------------
# Missing source fields regression tests - PR #7 review
# ---------------------------------------------------------


@pytest.fixture
def simplifyjobs_html():
    return """
    <table>
        <tr>
            <th>Company</th>
            <th>Role</th>
            <th>Location</th>
            <th>Application</th>
            <th>Age</th>
        </tr>
        <tr>
            <td>Achievers</td>
            <td>Junior Software Engineer</td>
            <td>Toronto, ON, Canada</td>
            <td>
                <a href="https://jobs.lever.co/example/job/apply">
                    Apply
                </a>
            </td>
            <td>2d</td>
        </tr>
        <tr>
            <td>Loop</td>
            <td>AI Software Engineer New Grad</td>
            <td>SF</td>
            <td>
                <a href="https://example.com/jobs/2">
                    Apply
                </a>
            </td>
            <td>1d</td>
        </tr>
    </table>
    """


def test_missing_description_is_preserved(
    scraper, simplifyjobs_html
):
    jobs = scraper.parse(simplifyjobs_html)

    assert len(jobs) == 2

    for job in jobs:
        assert job["description"] == ""


def test_missing_experience_is_preserved(
    scraper, simplifyjobs_html
):
    jobs = scraper.parse(simplifyjobs_html)

    assert len(jobs) == 2

    for job in jobs:
        assert job["experience_min"] is None
        assert job["experience_max"] is None


def test_experience_is_not_inferred_from_job_title(
    scraper, simplifyjobs_html
):
    jobs = scraper.parse(simplifyjobs_html)

    assert len(jobs) == 2

    assert jobs[0]["title"] == "Junior Software Engineer"
    assert jobs[0]["experience_min"] is None
    assert jobs[0]["experience_max"] is None

    assert jobs[1]["title"] == (
        "AI Software Engineer New Grad"
    )
    assert jobs[1]["experience_min"] is None
    assert jobs[1]["experience_max"] is None


def test_missing_fields_do_not_trigger_external_requests(
    scraper, simplifyjobs_html
):
    with patch("requests.Session.get") as mock_get:
        with patch("requests.get") as mock_requests_get:
            jobs = scraper.parse(simplifyjobs_html)

            mock_get.assert_not_called()
            mock_requests_get.assert_not_called()

    assert len(jobs) == 2

    assert jobs[0] == {
        "organization_name": "Achievers",
        "title": "Junior Software Engineer",
        "description": "",
        "experience_min": None,
        "experience_max": None,
        "location": "Toronto, ON, Canada",
        "source_url": (
            "https://jobs.lever.co/example/job/apply"
        ),
        "source_name": "github_hiring",
    }