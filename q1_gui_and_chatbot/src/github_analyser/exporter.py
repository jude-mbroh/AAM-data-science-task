"""
exporter.py
-----------
Writes a list of Repository objects to an``.xlsx`` file using openpyxl.

Design choice: I elected to keep this class separate from the scraper and GUI to enforce
the Single Responsibility Principle since OOP principles are being examined — the exporter 'knows nothing' about where
data came from or how the interface works.
"""

from __future__ import annotations

from pathlib import Path

import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from github_analyser.scraper import Repository


class ExcelExporter:
    """
    Serialises a collection of :class:`~github_analyser.scraper.Repository`
    objects to an Excel workbook.

    Parameters
    ----------
    repositories : list[Repository]
        The repos to export.
    username : str
        Used as the worksheet title and in the file name suggestion.
    """

    # Colours for the excel file are chosen to match the theme of the GUI

    _HEADER_FILL = PatternFill("solid", fgColor="1F4E79")   # Dark navy
    _HEADER_FONT = Font(color="FFFFFF", bold=True, size=11)
    _ALT_FILL    = PatternFill("solid", fgColor="D6E4F0")   # Light blue stripe

    def __init__(self, repositories: list[Repository], username: str) -> None:
        self._repos = repositories
        self._username = username

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    def save(self, file_path: str | Path) -> Path:
        """
        Write the workbook to *file_path* and return the resolved path.

        The parent directory is created automatically if it does not exist.

        Parameters
        ----------
        file_path : str | Path
            Destination ``.xlsx`` path.

        Returns
        -------
        Path
            The resolved absolute path of the saved file.
        """
        path = Path(file_path).with_suffix(".xlsx")
        path.parent.mkdir(parents=True, exist_ok=True)

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = f"{self._username[:28]}_repos"   # Sheet name ≤ 31 chars

        self._write_header(ws)
        self._write_rows(ws)
        self._auto_fit_columns(ws)
        self._freeze_header(ws)

        wb.save(path)
        return path.resolve()

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _write_header(self, ws) -> None:
        """Write the styled header row."""
        for col_idx, label in enumerate(Repository.columns(), start=1):
            cell = ws.cell(row=1, column=col_idx, value=label)
            cell.font = self._HEADER_FONT
            cell.fill = self._HEADER_FILL
            cell.alignment = Alignment(horizontal="center", vertical="center")

        ws.row_dimensions[1].height = 20

    def _write_rows(self, ws) -> None:
        """Write data rows with alternating row shading."""
        for row_idx, repo in enumerate(self._repos, start=2):
            for col_idx, value in enumerate(repo.to_row(), start=1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                cell.alignment = Alignment(vertical="center", wrap_text=False)
                # Alternate row shading for readability.
                if row_idx % 2 == 0:
                    cell.fill = self._ALT_FILL

    def _auto_fit_columns(self, ws) -> None:
        """
        Set column widths to the maximum content length in each column,
        capped at 60 characters to prevent absurdly wide columns from long
        descriptions.
        """
        for col_cells in ws.columns:
            max_len = max(
                len(str(cell.value)) if cell.value is not None else 0
                for cell in col_cells
            )
            col_letter = get_column_letter(col_cells[0].column)
            ws.column_dimensions[col_letter].width = min(max_len + 4, 60)

    @staticmethod
    def _freeze_header(ws) -> None:
        """Freeze the top row so it stays visible when scrolling."""
        ws.freeze_panes = "A2"
