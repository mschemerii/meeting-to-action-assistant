"""Application entry point: python -m meeting_to_action."""

import sys

from PySide6.QtWidgets import QApplication

from meeting_to_action.gui.main_window import MainWindow


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Meeting-to-Action Assistant")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
