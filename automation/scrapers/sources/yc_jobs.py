
"""
YC Work at a Startup public job listings scraper (BE-82).
Supports JSON script tags and Inertia.js data-page HTML attributes.
"""

import json
import re
from html import unescape
from typing import Any, Dict, List
from urllib.parse import urljoin

import requests

from automation.scrapers.base import BaseScraper
from automation.scrapers.normalizer import (
    normalize_experience,
    normalize_location,
    normalize_salary,
)
from automation.scrapers.registry import register_scraper


class YCJobsScraper(BaseScraper):
    """Scrapes publicly available YC startup job listings."""

    SOURCE_NAME = "yc_jobs"

    def fetch(self, url: str) -> str:
        response = requests.get(
            url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/131.0.0.0 Safari/537.36"
                ),
                "Accept": "text/html,application/xhtml+xml",
            },
            timeout=15,
        )

        response.raise_for_status()
        return response.text

    def parse(self, content: str) -> List[Dict[str, Any]]:
        """Parse job listings from embedded JSON and Inertia.js HTML."""

        if not content:
            return []

        records = []

        # 1. Parse JSON script tags.
        script_pattern = re.compile(
            r'<script[^>]*type=["\']application/json["\'][^>]*>'
            r"(.*?)</script>",
            re.DOTALL | re.IGNORECASE,
        )

        for match in script_pattern.findall(content):
            try:
                data = json.loads(unescape(match))
            except (json.JSONDecodeError, TypeError):
                continue

            records.extend(self._extract_jobs(data))

        # 2. Parse Inertia.js data-page attributes.
        # Supports both single-quoted and double-quoted HTML attributes.
        data_page_pattern = re.compile(
            r"\bdata-page\s*=\s*(['\"])(.*?)\1",
            re.DOTALL | re.IGNORECASE,
        )

        for match in data_page_pattern.findall(content):
            try:
                decoded_json = unescape(match[1])
                data = json.loads(decoded_json)
            except (json.JSONDecodeError, TypeError):
                continue

            records.extend(self._extract_jobs(data))

        # 3. Remove duplicate job records.
        unique_records = []
        seen = set()

        for job in records:
            key = (
                job.get("source_url"),
                job.get("organization_name"),
                job.get("title"),
            )

            if key in seen:
                continue

            seen.add(key)
            unique_records.append(job)

        return unique_records

    def _extract_jobs(self, data: Any) -> List[Dict[str, Any]]:
        """Extract jobs recursively without processing job lists twice."""

        jobs = []

        if isinstance(data, dict):

            # Common keys containing job listings.
            job_list_keys = ("jobs", "jobPostings")

            for key in job_list_keys:
                job_list = data.get(key)

                if isinstance(job_list, list):
                    for item in job_list:
                        if isinstance(item, dict):
                            jobs.append(self._normalize_job(item))

            # If the dictionary itself represents a job, normalize it.
            if self._is_job_record(data):
                jobs.append(self._normalize_job(data))

            # Search nested dictionaries and lists.
            # Skip job lists already processed above.
            for key, value in data.items():
                if key in job_list_keys:
                    continue

                if isinstance(value, (dict, list)):
                    jobs.extend(self._extract_jobs(value))

        elif isinstance(data, list):

            for item in data:
                if isinstance(item, dict):

                    if self._is_job_record(item):
                        jobs.append(self._normalize_job(item))
                    else:
                        jobs.extend(self._extract_jobs(item))

                elif isinstance(item, list):
                    jobs.extend(self._extract_jobs(item))

        return jobs

    @staticmethod
    def _is_job_record(data: Dict[str, Any]) -> bool:
        """Identify dictionaries that look like individual job records."""

        has_title = any(
            key in data
            for key in (
                "title",
                "role",
                "job_title",
            )
        )

        has_company = any(
            key in data
            for key in (
                "company",
                "company_name",
                "organization_name",
                "company_id",
            )
        )

        return has_title and has_company

    def _normalize_job(
        self,
        job: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Convert a raw YC job into the common scraper format."""

        experience = normalize_experience(
            job.get("experience")
            or job.get("experience_required")
            or job.get("min_experience")
        )

        salary = normalize_salary(
            job.get("salary")
            or job.get("salary_text")
            or job.get("salary_range")
        )

        location = normalize_location(
            job.get("location")
            or job.get("locations")
        )

        description = (
            job.get("description")
            or job.get("job_description")
            or job.get("description_html")
        )

        source_url = (
            job.get("url")
            or job.get("source_url")
            or job.get("job_url")
        )

        if source_url:
            source_url = urljoin(
                self.base_url,
                source_url,
            )

        return {
            "organization_name": (
                job.get("organization_name")
                or job.get("company")
                or job.get("company_name")
                or job.get("company_name_text")
            ),
            "title": (
                job.get("title")
                or job.get("role")
                or job.get("job_title")
            ),
            "description": description,
            "experience_min": (
                experience[0] if experience else None
            ),
            "experience_max": (
                experience[1] if experience else None
            ),
            "salary_text": (
                salary["original"] if salary else None
            ),
            "location": location,
            "source_url": source_url,
            "source_name": self.SOURCE_NAME,
        }


register_scraper("yc_jobs", YCJobsScraper)
