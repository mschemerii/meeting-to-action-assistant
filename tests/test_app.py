"""Smoke tests for the Week 4 foundation."""

from meeting_to_action import __version__
from meeting_to_action.gui.main_window import DESCRIPTIONS, SECTIONS


def test_version_is_defined():
    assert __version__ == "0.1.0"


def test_navigation_sections():
    assert SECTIONS == ("Meetings", "Action Items", "Search History")
    assert len(DESCRIPTIONS) == len(SECTIONS)


def test_window_navigation(qt_app):
    from meeting_to_action.gui.main_window import MainWindow

    window = MainWindow()
    assert window.navigation.count() == 3
    assert window.pages.currentIndex() == 0
    window.navigation.setCurrentRow(2)
    assert window.pages.currentIndex() == 2
    window.close()
