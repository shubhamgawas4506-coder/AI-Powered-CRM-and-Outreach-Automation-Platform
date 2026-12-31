
"""
YC Work at a Startup public job listings scraper (BE-82).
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
            headers={"User-Agent": "Mozilla/5.0"},
            timeout=15,
        )
        response.raise_for_status()
        return response.text

    def parse(self, content: str) -> List[Dict[str, Any]]:
        if not content:
            return []

        html = unescape(content)
        records = []

        # Parse embedded JSON when the page contains structured job data.
        for match in re.findall(
            r'<script[^>]*type=["\']application/json["\'][^>]*>(.*?)</script>',
            html,
            re.DOTALL | re.IGNORECASE,
        ):
            try:
                data = json.loads(match)
            except json.JSONDecodeError:
                continue

            records.extend(self._extract_jobs(data))

        return records

    def _extract_jobs(self, data: Any) -> List[Dict[str, Any]]:
        jobs = []

        if isinstance(data, dict):
            if isinstance(data.get("jobs"), list):
                for job in data["jobs"]:
                    if isinstance(job, dict):
                        jobs.append(self._normalize_job(job))

            for value in data.values():
                if isinstance(value, (dict, list)):
                    jobs.extend(self._extract_jobs(value))

        elif isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    jobs.append(self._normalize_job(item))
                else:
                    jobs.extend(self._extract_jobs(item))

        return jobs

    def _normalize_job(self, job: Dict[str, Any]) -> Dict[str, Any]:
        experience = normalize_experience(
            job.get("experience") or job.get("experience_required")
        )
        salary = normalize_salary(
            job.get("salary") or job.get("salary_text")
        )
        location = normalize_location(
            job.get("location")
        )

        description = job.get("description") or job.get("job_description")

        source_url = job.get("url") or job.get("source_url")
        if source_url:
            source_url = urljoin(self.base_url, source_url)

        return {
            "organization_name": job.get("organization_name")
            or job.get("company")
            or job.get("company_name"),
            "title": job.get("title") or job.get("role"),
            "description": description,
            "experience_min": experience[0] if experience else None,
            "experience_max": experience[1] if experience else None,
            "salary_text": salary["original"] if salary else None,
            "location": location,
            "source_url": source_url,
            "source_name": self.SOURCE_NAME,
        }


register_scraper("yc_jobs", YCJobsScraper)
