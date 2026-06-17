"""
worker.py
---------
QThread-based worker that runs the GitHub scraper on a background thread,this keeps
the GUI responsive.

Qt's threading model requires that all UI updates happen on the main thread.
Also, ommunication from the worker back to the GUI is achieved via Qt signals,
which are thread-safe by design.  The worker emits:

* ``finished(list)``  — the scraped repo list on success.
* ``error(str)``      — a human-readable error message on failure.
* ``progress(str)``   — optional status strings for the status bar.
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QThread, Signal

from github_analyser.scraper import GitHubScraper, Repository


class ScraperWorker(QThread):
    """
    Background thread that runs :class:`~github_analyser.scraper.GitHubScraper`
    and emits the results via Qt signals.

    Parameters
    ----------
    username : str
        GitHub username to scrape.
    """

    # Signals are class-level descriptors in Qt.
    finished = Signal(list)   # Emits list[Repository]
    error    = Signal(str)    # Emits error message
    progress = Signal(str)    # Emits status text

    def __init__(self, username: str, parent: Any = None) -> None:
        super().__init__(parent)
        self._username = username

    # ------------------------------------------------------------------
    # QThread interface
    # ------------------------------------------------------------------

    def run(self) -> None:
        """Entry point executed on the worker thread."""

        try:
            self.progress.emit(f"Connecting to GitHub for '{self._username}'…")
            scraper = GitHubScraper(self._username)
            repos: list[Repository] = scraper.fetch_repositories()
            self.progress.emit(f"Found {len(repos)} repositories.")
            self.finished.emit(repos)
        except Exception as exc:
            self.error.emit(str(exc))
