"""
scraper.py
----------
This file scrapes the public GitHub repository list for a given username using HTTP
requests and HTML parsing. Deliberately avoids the GitHub API and the
`github` Python package, as required by the task brief.

Pagination is handled automatically — GitHub shows 30 repos per page, so
multiple requests are issued until no further pages exist.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Optional

import requests
from bs4 import BeautifulSoup


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class Repository:
    """Represents a single GitHub repository."""

    name: str
    description: str
    language: Optional[str]
    stars: int
    forks: int
    updated: str

    def to_row(self) -> list:
        """Return a flat list suitable for writing as a spreadsheet row."""
        return [
            self.name,
            self.description,
            self.language or "N/A",
            self.stars,
            self.forks,
            self.updated,
        ]

    @classmethod
    def columns(cls) -> list[str]:
        """Return the column headers matching ``to_row`` order."""
        return ["Repository Name", "Description", "Language", "Stars", "Forks", "Last Updated"]


# ---------------------------------------------------------------------------
# Scraper
# ---------------------------------------------------------------------------

class GitHubScraper:
    """
    Fetches all public repositories for a GitHub user by scraping the
    public HTML profile pages.

    Parameters
    ----------
    username : str
        The GitHub username to query.
    delay : float
        Seconds to wait between paginated requests — courteous to the server
        and reduces the chance of rate-limiting.
    timeout : int
        HTTP request timeout in seconds.
    """

    _BASE_URL = "https://github.com"
    _HEADERS = {
        # Identify ourselves as a browser to avoid trivial bot-detection. (Workaround suggested by AI agents)
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0 Safari/537.36"
        ),
        "Accept-Language": "en-GB,en;q=0.9",
    }

    def __init__(self, username: str, delay: float = 0.5, timeout: int = 15) -> None:
        self.username = username.strip()
        self.delay = delay
        self.timeout = timeout

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def fetch_repositories(self) -> list[Repository]:
        """
        Scrape all public repositories for the user.

        Returns
        -------
        list[Repository]
            Ordered as GitHub presents them (default: recently pushed).

        Raises
        ------
        ValueError
            If the user does not exist or has a private/empty profile.
        requests.RequestException
            On network failures.
        """
        repos: list[Repository] = []
        page = 1

        while True:
            url = (
                f"{self._BASE_URL}/{self.username}"
                f"?page={page}&tab=repositories"
            )
            response = self._get(url)
            page_repos = self._parse_repos(response.text)

            if not page_repos:
                break

            repos.extend(page_repos)
            page += 1
            time.sleep(self.delay)

        if not repos and page == 1:
            # First page returned nothing — the user likely doesn't exist.
            raise ValueError(
                f"No repositories found for '{self.username}'. "
                "Check that the username exists and has public repositories."
            )

        return repos

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _get(self, url: str) -> requests.Response:
        """Issue a GET request and raise on HTTP errors."""
        response = requests.get(url, headers=self._HEADERS, timeout=self.timeout)
        response.raise_for_status()
        return response

    def _parse_repos(self, html: str) -> list[Repository]:
        """
        Parse a single repositories page and return the repos found.

        GitHub renders each repository as an ``<li>`` element with
        ``itemprop="owns"``. We locate these and extract the relevant fields.
        """
        soup = BeautifulSoup(html, "html.parser")
        items = soup.find_all("li", attrs={"itemprop": "owns"})
        repos: list[Repository] = []

        for item in items:
            name = self._extract_name(item)
            if not name:
                continue

            repos.append(
                Repository(
                    name=name,
                    description=self._extract_description(item),
                    language=self._extract_language(item),
                    stars=self._extract_count(item, "stargazers"),
                    forks=self._extract_count(item, "forks"),
                    updated=self._extract_updated(item),
                )
            )

        return repos

    # ------------------------------------------------------------------
    # Field extractors — each is isolated so failures don't 'cascade'.
    # ------------------------------------------------------------------

    @staticmethod
    def _extract_name(item: BeautifulSoup) -> str:
        """Extract the repository name from an <li> block."""
        tag = item.find("a", attrs={"itemprop": "name codeRepository"})
        return tag.get_text(strip=True) if tag else ""

    @staticmethod
    def _extract_description(item: BeautifulSoup) -> str:
        tag = item.find("p", attrs={"itemprop": "description"})
        return tag.get_text(strip=True) if tag else ""

    @staticmethod
    def _extract_language(item: BeautifulSoup) -> Optional[str]:
        tag = item.find("span", attrs={"itemprop": "programmingLanguage"})
        return tag.get_text(strip=True) if tag else None

    @staticmethod
    def _extract_count(item: BeautifulSoup, link_fragment: str) -> int:
        """
        Extract a numeric count (stars or forks) from a link whose href
        contains ``link_fragment``.
        """
        tag = item.find("a", href=lambda h: h and link_fragment in h)
        if not tag:
            return 0
        text = tag.get_text(strip=True).replace(",", "")
        try:
            return int(text)
        except ValueError:
            return 0

    @staticmethod
    def _extract_updated(item: BeautifulSoup) -> str:
        tag = item.find("relative-time")
        if tag:
            # The ``datetime`` attribute holds an ISO 8601 string.
            return tag.get("datetime", tag.get_text(strip=True))
        return ""
