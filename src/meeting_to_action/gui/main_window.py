"""Small, honest Week 4 desktop shell: no backend features yet."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

SECTIONS = ("Meetings", "Action Items", "Search History")

DESCRIPTIONS = (
    "Transcript import and extraction will be implemented in Week 5.",
    "Persistent assignments and completion controls will be implemented in Week 7.",
    "Evidence-supported historical retrieval will be implemented in Week 6.",
)


class MainWindow(QMainWindow):
    """A navigable desktop shell for the capstone."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Meeting-to-Action Assistant")
        self.resize(960, 600)

        root = QWidget(self)
        layout = QHBoxLayout(root)

        self.navigation = QListWidget(root)
        self.navigation.addItems(SECTIONS)
        self.navigation.setFixedWidth(190)
        self.navigation.setObjectName("navigation")
        layout.addWidget(self.navigation)

        self.pages = QStackedWidget(root)
        self.pages.setObjectName("pages")
        for section, description in zip(SECTIONS, DESCRIPTIONS):
            page = QWidget(self.pages)
            page_layout = QVBoxLayout(page)
            heading = QLabel(section, page)
            heading.setObjectName("page_title")
            heading.setStyleSheet("font-size: 22px; font-weight: 600;")
            description_label = QLabel(description, page)
            description_label.setWordWrap(True)
            description_label.setAlignment(Qt.AlignmentFlag.AlignTop)
            page_layout.addWidget(heading)
            page_layout.addWidget(description_label)
            page_layout.addStretch()
            self.pages.addWidget(page)
        layout.addWidget(self.pages, 1)

        self.navigation.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.navigation.setCurrentRow(0)
        self.setCentralWidget(root)
        self.statusBar().showMessage("Week 4 foundation — local desktop shell")
