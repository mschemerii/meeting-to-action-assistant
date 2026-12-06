"""Desktop UI smoke tests."""
from meeting_to_action import __version__
from meeting_to_action.gui.main_window import DESCRIPTIONS, SECTIONS

def test_version_is_defined():
    assert __version__ == "0.1.0"

def test_navigation_sections():
    assert SECTIONS == ("Meetings","Action Items","Search History","Configuration","Reports","Dashboard")
    assert len(DESCRIPTIONS) == len(SECTIONS)

def test_window_navigation(qt_app):
    from meeting_to_action.gui.main_window import MainWindow
    window = MainWindow()
    assert window.navigation.count() == 6
    assert window.pages.currentIndex() == 0
    window.navigation.setCurrentRow(3)
    assert window.pages.currentIndex() == 3
    assert window.database_input.text()
    assert window.llm_url_input.text().startswith("http://")
    assert window.test_database_button.isEnabled()
    assert not window.test_llm_button.isEnabled()
    assert window.model_path_input.text().endswith('.gguf')
    assert window.start_llama_button.isEnabled()
    assert window.stop_llama_button.isEnabled() is False
    window.close()
