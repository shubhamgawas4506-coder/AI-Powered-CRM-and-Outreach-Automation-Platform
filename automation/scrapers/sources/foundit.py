
"""Public Foundit fresher job scraper."""

import logging
import re
from html.parser import HTMLParser
from urllib.parse import urljoin

import requests

from automation.scrapers.base import BaseScraper
from automation.scrapers.normalizer import (
    normalize_experience,
    normalize_location,
)

logger = logging.getLogger(__name__)

BASE_URL = "https://www.foundit.in"
SEARCH_URL = "https://www.foundit.in/search/fresher-jobs?query=fresher"


class HTMLNode:
    """Small HTML tree node used by the built-in HTML parser."""

    def __init__(self, tag="", attrs=None):
        self.tag = tag
        self.attrs = dict(attrs or [])
        self.children = []

    def text(self):
        parts = []

        for child in self.children:
            if isinstance(child, HTMLNode):
                parts.append(child.text())
            else:
                parts.append(child)

        return " ".join(" ".join(parts).split())

    def has_class(self, class_name):
        return class_name in self.attrs.get("class", "").split()

    def find_all(self, tag=None, class_name=None, element_id=None):
        matches = []

        for child in self.children:
            if not isinstance(child, HTMLNode):
                continue

            tag_match = tag is None or child.tag == tag
            class_match = (
                class_name is None or child.has_class(class_name)
            )
            id_match = (
                element_id is None
                or child.attrs.get("id") == element_id
            )

            if tag_match and class_match and id_match:
                matches.append(child)

            matches.extend(
                child.find_all(tag, class_name, element_id)
            )

        return matches

    def first(self, tag=None, class_name=None, element_id=None):
        matches = self.find_all(tag, class_name, element_id)
        return matches[0] if matches else None


class _TreeParser(HTMLParser):
    """Convert HTML into a simple tree."""

    VOID_TAGS = {
        "area", "base", "br", "col", "embed", "hr", "img",
        "input", "link", "meta", "param", "source", "track", "wbr",
    }

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = HTMLNode("document")
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        node = HTMLNode(tag, attrs)
        self.stack[-1].children.append(node)

        if tag not in self.VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.stack[-1].children.append(HTMLNode(tag, attrs))

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        if data.strip():
            self.stack[-1].children.append(data)


def _parse_html(html):
    parser = _TreeParser()
    parser.feed(html)
    parser.close()
    return parser.root


class FounditScraper(BaseScraper):
    """Scrape publicly accessible Foundit job listings."""

    def __init__(
        self,
        source_id="foundit",
        base_url=SEARCH_URL,
        snapshot_dir="snapshots",
    ):
        super().__init__(
            source_id=source_id,
            base_url=base_url,
            snapshot_dir=snapshot_dir,
        )

        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (compatible; PublicJobScraper/1.0)"
            )
        })

    def fetch(self, url):
        """Fetch a publicly accessible page."""
        response = self.session.get(url, timeout=20)
        response.raise_for_status()
        return response.text

    def _parse_job_details(self, html):
        """Extract description and additional details from a job page."""
        root = _parse_html(html)
        page_text = root.text()

        description_node = root.first(
            element_id="descriptionContent"
        )
        description = (
            description_node.text()
            if description_node else None
        )

        info = root.first(element_id="moreInfoSection")
        more_info = {}

        if info:
            for item in info.find_all(
                class_name="job-info__item"
            ):
                label_node = item.first(
                    class_name="job-info__label"
                )
                value_node = item.first(
                    class_name="job-info__value"
                )

                if label_node and value_node:
                    label = label_node.text().rstrip(":").lower()
                    more_info[label] = value_node.text()

        experience_raw = None

        experience_match = re.search(
            r"\b(fresher|\d+\s*(?:-|to)\s*\d+\s*years?"
            r"|\d+\s*years?)\b",
            page_text,
            re.IGNORECASE,
        )

        if experience_match:
            experience_raw = experience_match.group(0)

        experience = (
            normalize_experience(experience_raw)
            if experience_raw else None
        )

        salary_text = None

        salary_match = re.search(
            r"(?:salary|compensation)\s*[:\-]?\s*"
            r"(not disclosed|₹[\d,.\s-]+"
            r"(?:lpa|lakhs?|per annum)?)",
            page_text,
            re.IGNORECASE,
        )

        if salary_match:
            salary_text = salary_match.group(1).strip()

        if not salary_text and re.search(
            r"\bnot disclosed\b", page_text, re.IGNORECASE
        ):
            salary_text = "Not Disclosed"

        return {
            "description": description,
            "experience_min": experience[0] if experience else None,
            "experience_max": experience[1] if experience else None,
            "salary_text": salary_text,
            "job_type": more_info.get("job type"),
            "industry": more_info.get("industry"),
            "function": more_info.get("function"),
            "employment_type": more_info.get("employment type"),
        }

    def parse(self, content):
        """Parse job cards and enrich them from public detail pages."""
        root = _parse_html(content)
        cards = root.find_all(class_name="job-card__main")
        jobs = []

        for card in cards:
            title_node = card.first(
                tag="h2", class_name="jobCardTitle"
            )
            company_node = card.first(
                class_name="jobCardCompany"
            )
            location_node = card.first(
                class_name="jobCardLocation"
            )

            if not title_node:
                continue

            link_node = title_node.first(tag="a")

            if not link_node:
                continue

            href = link_node.attrs.get("href", "").strip()

            if not href:
                continue

            title = title_node.text()
            organization = (
                company_node.text() if company_node else None
            )
            location = (
                location_node.text() if location_node else None
            )

            source_url = urljoin(BASE_URL, href)

            job = {
                "organization_name": organization,
                "title": title,
                "description": None,
                "experience_min": None,
                "experience_max": None,
                "salary_text": None,
                "location": normalize_location(location),
                "source_url": source_url,
                "source_name": "foundit",
            }

            # Only fetch publicly accessible job detail pages.
            # Never attempt to bypass login or CAPTCHA.
            if source_url.startswith(BASE_URL + "/job/"):
                try:
                    detail_html = self.fetch(source_url)
                    job.update(
                        self._parse_job_details(detail_html)
                    )
                except requests.RequestException as exc:
                    logger.warning(
                        "Could not fetch Foundit job details: %s",
                        exc,
                    )

            jobs.append(job)

        return jobs
