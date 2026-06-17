"""
main.py
-------
This file serves as the program's entry point.
"""

import sys
from pathlib import Path

# Ensuring that the src/ directory is located correctly
sys.path.insert(0, str(Path(__file__).parent / "src"))

from PySide6.QtWidgets import QApplication

from github_analyser.gui.main_window import MainWindow


def main() -> None:
    """Initialise and launch the application."""
    
    app = QApplication(sys.argv)
    app.setApplicationName("GitHub Analyser")
    app.setOrganizationName("Jude Mbroh")

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
