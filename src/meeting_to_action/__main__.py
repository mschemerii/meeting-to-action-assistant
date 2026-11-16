"""Application entry point: python -m meeting_to_action."""

import os
import sys

from PySide6.QtWidgets import QApplication

from meeting_to_action.gui.main_window import MainWindow


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Meeting-to-Action Assistant")
    window = MainWindow()
    if os.environ.get("MEETING_TO_ACTION_AUTO_START_LLAMA") == "1":
        # QProcess starts before the window is shown; readiness is checked asynchronously.
        window._start_llama()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
