"""
main_window.py
--------------
This file defines the primary application window.  It is split into two panels:

Left panel  — repository scraper (username input, file path selector, fetch button,
               results table, export button).
Right panel — Gemini AI chatbot (it only becomes active after a successful scrape).

Design
-----------
The window owns a :class:`~github_analyser.worker.ScraperWorker` (QThread)
and a :class:`~github_analyser.gemini_client.GeminiClient`.  Both are
instantiated 'lazily' — the worker when the user clicks *Fetch*, and the
Gemini client when the worker finishes successfully.

All cross-thread communication uses Qt signals/slots, ensuring thread safety.
"""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QStatusBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QFrame,
    QGroupBox,
)

from github_analyser.exporter import ExcelExporter
from github_analyser.gemini_client import GeminiClient
from github_analyser.scraper import Repository
from github_analyser.worker import ScraperWorker


# ---------------------------------------------------------------------------
# Stylesheet — the place dedicated to managing the visual design
# ---------------------------------------------------------------------------

_STYLESHEET = """
QMainWindow, QWidget {
    background-color: #1e1e2e;
    color: #cdd6f4;
    font-size: 13px;
}

QGroupBox {
    border: 1px solid #45475a;
    border-radius: 6px;
    margin-top: 10px;
    padding-top: 10px;
    font-weight: bold;
    color: #89b4fa;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 6px;
}

QLineEdit {
    background-color: #313244;
    border: 1px solid #45475a;
    border-radius: 4px;
    padding: 6px 10px;
    color: #cdd6f4;
}

QLineEdit:focus {
    border-color: #89b4fa;
}

QPushButton {
    background-color: #89b4fa;
    color: #1e1e2e;
    border: none;
    border-radius: 4px;
    padding: 7px 16px;
    font-weight: bold;
}

QPushButton:hover {
    background-color: #b4befe;
}

QPushButton:pressed {
    background-color: #74c7ec;
}

QPushButton:disabled {
    background-color: #45475a;
    color: #6c7086;
}

QTableWidget {
    background-color: #181825;
    alternate-background-color: #1e1e2e;
    border: 1px solid #45475a;
    border-radius: 4px;
    gridline-color: #313244;
}

QHeaderView::section {
    background-color: #1F4E79;
    color: #ffffff;
    font-weight: bold;
    padding: 6px;
    border: none;
}

QTextEdit {
    background-color: #181825;
    border: 1px solid #45475a;
    border-radius: 4px;
    padding: 8px;
    color: #cdd6f4;
    line-height: 1.5;
}

QStatusBar {
    background-color: #181825;
    color: #a6e3a1;
}

QScrollBar:vertical {
    background: #313244;
    width: 8px;
    border-radius: 4px;
}

QScrollBar::handle:vertical {
    background: #585b70;
    border-radius: 4px;
}
"""


# ---------------------------------------------------------------------------
# Chat bubble widget
# ---------------------------------------------------------------------------

class ChatBubble(QFrame):
    """A styled label that renders a single chat message."""

    _USER_COLOUR = "#313244"
    _AI_COLOUR   = "#1e3a5f"

    def __init__(self, text: str, is_user: bool, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        colour = self._USER_COLOUR if is_user else self._AI_COLOUR
        sender = "You" if is_user else "AI Assistant"

        self.setStyleSheet(
            f"background-color: {colour}; border-radius: 8px; "
            "padding: 8px; margin: 2px 0;"
        )

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 6, 8, 6)
        layout.setSpacing(2)

        sender_label = QLabel(sender)
        sender_label.setStyleSheet(
            "font-weight: bold; color: #89b4fa; font-size: 11px; background: transparent;"
        )
        layout.addWidget(sender_label)

        text_label = QLabel(text)
        text_label.setWordWrap(True)
        text_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        text_label.setStyleSheet("background: transparent; color: #cdd6f4;")
        layout.addWidget(text_label)


# ---------------------------------------------------------------------------
# Chat panel
# ---------------------------------------------------------------------------

class ChatPanel(QWidget):
    """
    The right-hand AI chatbot panel.

    Displays a scrollable history of chat bubbles and an input box.
    Disabled until repository data has been successfully loaded.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._client: Optional[GeminiClient] = None
        self._setup_ui()

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(8)

        group = QGroupBox("AI Repository Assistant")
        group_layout = QVBoxLayout(group)

        # Scrollable bubble container
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        self._bubble_container = QWidget()
        self._bubble_layout = QVBoxLayout(self._bubble_container)
        self._bubble_layout.setAlignment(Qt.AlignTop)
        self._bubble_layout.setSpacing(6)
        self._scroll.setWidget(self._bubble_container)

        group_layout.addWidget(self._scroll)

        # Placeholder label
        self._placeholder = QLabel(
            "Fetch a GitHub user's repositories first,\n"
            "then ask questions about them here."
        )
        self._placeholder.setAlignment(Qt.AlignCenter)
        self._placeholder.setStyleSheet("color: #6c7086; font-size: 13px; background: transparent;")
        self._bubble_layout.addWidget(self._placeholder)

        # Input row
        input_row = QHBoxLayout()
        self._input = QLineEdit()
        self._input.setPlaceholderText("Ask something about the repositories…")
        self._input.setEnabled(False)
        self._input.returnPressed.connect(self._send)

        self._send_btn = QPushButton("Send")
        self._send_btn.setEnabled(False)
        self._send_btn.setFixedWidth(80)
        self._send_btn.clicked.connect(self._send)

        input_row.addWidget(self._input)
        input_row.addWidget(self._send_btn)

        group_layout.addLayout(input_row)
        root.addWidget(group)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def initialise_with_repos(self, repos: list[Repository]) -> None:
        """
        Initialise the Gemini client with the scraped repos and activate
        the input controls.
        """
        try:
            self._client = GeminiClient(repositories=repos)
        except EnvironmentError as exc:
            QMessageBox.warning(
                self,
                "AI Setup Failed",
                str(exc),
            )
            return

        # Remove placeholder, enable controls.
        self._placeholder.hide()
        self._input.setEnabled(True)
        self._send_btn.setEnabled(True)
        self._input.setFocus()

        self._add_bubble(
            f"Loaded {len(repos)} repositories.  "
            "Ask me anything about them!",
            is_user=False,
        )

    # ------------------------------------------------------------------
    # Private slots
    # ------------------------------------------------------------------

    def _send(self) -> None:
        message = self._input.text().strip()
        if not message or self._client is None:
            return

        self._input.clear()
        self._add_bubble(message, is_user=True)

        # Disable input while waiting for response (this will avoid duplicate sends).
        self._input.setEnabled(False)
        self._send_btn.setEnabled(False)

        try:
            reply = self._client.send_message(message)
        except Exception as exc:  # pylint: disable=broad-except
            reply = f"Error communicating with Gemini: {exc}"

        self._add_bubble(reply, is_user=False)
        self._input.setEnabled(True)
        self._send_btn.setEnabled(True)
        self._input.setFocus()

    def _add_bubble(self, text: str, is_user: bool) -> None:
        bubble = ChatBubble(text, is_user, self._bubble_container)
        self._bubble_layout.addWidget(bubble)
        # Scroll to bottom after adding.
        QApplication.processEvents()
        self._scroll.verticalScrollBar().setValue(
            self._scroll.verticalScrollBar().maximum()
        )


# ---------------------------------------------------------------------------
# Scraper panel
# ---------------------------------------------------------------------------

class ScraperPanel(QWidget):
    """
    The left-hand scraper panel.

    Holds the username / file path inputs, the Fetch button, a results
    table, and the Export to Excel button.
    """

    def __init__(self, on_repos_loaded, parent: QWidget | None = None) -> None:
        """
        Parameters
        ----------
        on_repos_loaded : Callable[[list[Repository]], None] (AI used for syntax here)
            Callback invoked with the repo list once scraping succeeds.
        """
        super().__init__(parent)
        self._on_repos_loaded = on_repos_loaded
        self._repos: list[Repository] = []
        self._worker: Optional[ScraperWorker] = None
        self._setup_ui()

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setSpacing(8)

        # --- Input group ---
        input_group = QGroupBox("GitHub Repository Scraper")
        input_layout = QVBoxLayout(input_group)
        input_layout.setSpacing(8)

        # Username row
        user_row = QHBoxLayout()
        user_row.addWidget(QLabel("GitHub Username:"))
        self._username_edit = QLineEdit()
        self._username_edit.setPlaceholderText("e.g. torvalds")
        user_row.addWidget(self._username_edit)
        input_layout.addLayout(user_row)

        # File path row
        path_row = QHBoxLayout()
        path_row.addWidget(QLabel("Save location:"))
        self._path_edit = QLineEdit()
        self._path_edit.setPlaceholderText("e.g. /Users/You/Desktop/repos.xlsx")
        browse_btn = QPushButton("Browse…")
        browse_btn.setFixedWidth(90)
        browse_btn.clicked.connect(self._browse_path)
        path_row.addWidget(self._path_edit)
        path_row.addWidget(browse_btn)
        input_layout.addLayout(path_row)

        # Fetch button
        self._fetch_btn = QPushButton("Fetch Repositories")
        self._fetch_btn.clicked.connect(self._fetch)
        input_layout.addWidget(self._fetch_btn)

        root.addWidget(input_group)

        # --- Results table ---
        results_group = QGroupBox("Results")
        results_layout = QVBoxLayout(results_group)

        self._table = QTableWidget(0, len(Repository.columns()))
        self._table.setHorizontalHeaderLabels(Repository.columns())
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self._table.setAlternatingRowColors(True)
        self._table.setEditTriggers(QTableWidget.NoEditTriggers)
        self._table.setSelectionBehavior(QTableWidget.SelectRows)
        self._table.verticalHeader().setVisible(False)
        results_layout.addWidget(self._table)

        self._count_label = QLabel("No repositories loaded.")
        self._count_label.setStyleSheet("color: #6c7086;")
        results_layout.addWidget(self._count_label)

        root.addWidget(results_group, stretch=1)

        # --- Export button ---
        self._export_btn = QPushButton("Export to Excel")
        self._export_btn.setEnabled(False)
        self._export_btn.clicked.connect(self._export)
        root.addWidget(self._export_btn)

    # ------------------------------------------------------------------
    # Slots
    # ------------------------------------------------------------------

    def _browse_path(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Choose save location",
            str(Path.home() / "repos.xlsx"),
            "Excel Files (*.xlsx)",
        )
        if path:
            self._path_edit.setText(path)

    def _fetch(self) -> None:
        username = self._username_edit.text().strip()
        if not username:
            QMessageBox.warning(self, "Input Required", "Please enter a GitHub username.")
            return

        self._fetch_btn.setEnabled(False)
        self._export_btn.setEnabled(False)
        self._table.setRowCount(0)
        self._repos = []

        self._worker = ScraperWorker(username, parent=self)
        self._worker.finished.connect(self._on_finished)
        self._worker.error.connect(self._on_error)
        self._worker.progress.connect(self._on_progress)
        self._worker.start()

    def _on_finished(self, repos: list[Repository]) -> None:
        self._repos = repos
        self._populate_table(repos)
        self._count_label.setText(f"{len(repos)} repositories found.")
        self._fetch_btn.setEnabled(True)
        self._export_btn.setEnabled(True)
        self._on_repos_loaded(repos)

    def _on_error(self, message: str) -> None:
        QMessageBox.critical(self, "Scrape Error", message)
        self._fetch_btn.setEnabled(True)
        self._count_label.setText("Error — please try again.")

    def _on_progress(self, message: str) -> None:
        # Relay progress to the status bar via the parent window.
        if self.window():
            self.window().statusBar().showMessage(message)

    def _export(self) -> None:
        save_path = self._path_edit.text().strip()
        if not save_path:
            QMessageBox.warning(
                self, "No Path", "Please enter or browse for a save location."
            )
            return

        username = self._username_edit.text().strip()
        try:
            exporter = ExcelExporter(self._repos, username)
            saved_to = exporter.save(save_path)
            QMessageBox.information(
                self,
                "Export Successful",
                f"Saved {len(self._repos)} repositories to:\n{saved_to}",
            )
        except Exception as exc:  # pylint: disable=broad-except
            QMessageBox.critical(self, "Export Failed", str(exc))

    def _populate_table(self, repos: list[Repository]) -> None:
        self._table.setRowCount(len(repos))
        for row, repo in enumerate(repos):
            for col, value in enumerate(repo.to_row()):
                item = QTableWidgetItem(str(value))
                item.setFlags(Qt.ItemIsSelectable | Qt.ItemIsEnabled)
                self._table.setItem(row, col, item)


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------

class MainWindow(QMainWindow):
    """
    Top-level application window.

    Composes :class:`ScraperPanel` (left) and :class:`ChatPanel` (right)
    inside a ``QSplitter`` so the user can resize them.

    Hover the cursor over the dot in between the two panels, then click and drag to resize.
    """

    _WINDOW_TITLE = "GitHub Analyser — Jude Mbroh"
    _MIN_SIZE     = (1100, 650)

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(self._WINDOW_TITLE)
        self.setMinimumSize(*self._MIN_SIZE)
        self.setStyleSheet(_STYLESHEET)

        self._chat_panel = ChatPanel()
        self._scraper_panel = ScraperPanel(
            on_repos_loaded=self._chat_panel.initialise_with_repos
        )

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(self._scraper_panel)
        splitter.addWidget(self._chat_panel)
        splitter.setSizes([600, 500])
        splitter.setHandleWidth(4)

        self.setCentralWidget(splitter)
        self.setStatusBar(QStatusBar())
        self.statusBar().showMessage("Ready.  Enter a GitHub username to begin.")
