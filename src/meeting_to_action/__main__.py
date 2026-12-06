"""Application entry point: python -m meeting_to_action."""

import os
import sys

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication

from meeting_to_action.gui.main_window import MainWindow


def main() -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName("Meeting-to-Action Assistant")
    window = MainWindow()
    window.show()
    if os.environ.get("MEETING_TO_ACTION_AUTO_START_LLAMA", "1") != "0":
        QTimer.singleShot(0, window._start_llama)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
