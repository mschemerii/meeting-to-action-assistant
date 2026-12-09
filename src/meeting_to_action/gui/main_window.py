"""Week 4 desktop interface with real local database and LLM diagnostics."""
from __future__ import annotations

from pathlib import Path
import socket

from PySide6.QtCore import QThread, Signal, Qt, QProcess, QTimer, QEvent
from PySide6.QtWidgets import (
    QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton,
    QScrollArea, QStackedWidget, QVBoxLayout, QWidget, QDialog, QComboBox, QInputDialog, QApplication,
    QTreeWidget,
)

from meeting_to_action.configuration import (
    database_path, llm_model, llm_url, model_path, binary_path, settings,
)
from meeting_to_action.llm_health import test_llm, normalized_local_base_url, wait_for_local_model
from meeting_to_action.local_runtime import runtime_status, default_models_dir
from meeting_to_action.evaluation_runtime import evaluation_runtime, server_arguments
from meeting_to_action.storage import (
    database_health, initialize_database, import_meeting, list_meetings, get_meeting,
    get_extraction, list_action_items, save_extraction, set_processing_status, change_action_status, action_history
)
from meeting_to_action.ingestion import read_transcript
from meeting_to_action.extraction import extract_meeting
from meeting_to_action.history import answer_history, task_lookup, conservative_question_answer
from meeting_to_action.gui.week8 import Week8Mixin
from meeting_to_action import tasks

SECTIONS = ("Meetings", "Action Items", "Search History", "Configuration", "Reports", "Dashboard")
DESCRIPTIONS = (
    "Import TXT, DOCX or text-based PDF files, process locally, and inspect evidence.",
    "Review extracted actions and jump to their transcript evidence; track completion and review history.",
    "Search stored transcripts and generate locally grounded answers.",
    "Check local database integrity and verify the LLM answers a real prompt.",
    "Generate daily, weekly, sprint and custom reports from persisted task records.",
    "Inspect current task and sprint progress.",
)


class OperationThread(QThread):
    """Run slow file, database and network operations without blocking Qt."""

    result_ready = Signal(object, object)

    def __init__(self, operation, parent=None):
        super().__init__(parent)
        self.operation = operation

    def run(self):
        try:
            self.result_ready.emit(self.operation(), None)
        except Exception as error:
            self.result_ready.emit(None, str(error))


class LifecycleProgress(QDialog):
    """Only the lifecycle controller may dismiss this notification."""
    def reject(self):
        pass

    def closeEvent(self, event):
        event.ignore()


class MainWindow(QMainWindow, Week8Mixin):
    """A small, usable local desktop foundation."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("Meeting-to-Action Assistant")
        self.resize(1050, 650)
        self._workers: list[OperationThread] = []
        self._managed_model_ready = False
        self._closing = False
        self._allow_close = False
        self._stopping = False
        self._generation = 0
        self._progress = None
        self._restart = False
        self._loaded_name = ""
        self._startup_error = None
        self.llama_process = QProcess(self)
        self.llama_process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.llama_process.errorOccurred.connect(self._llama_error)
        self.llama_process.finished.connect(self._llama_finished)
        self.llama_process.started.connect(self._llama_started)
        self.llama_process.readyReadStandardOutput.connect(self._drain_log)
        self._log = ''
        self._kill_timer = QTimer(self)
        self._kill_timer.setSingleShot(True)
        self._kill_timer.timeout.connect(self._force_stop)

        root = QWidget(self)
        layout = QHBoxLayout(root)
        self.navigation = QListWidget(root)
        self.navigation.addItems(SECTIONS)
        self.navigation.setFixedWidth(190)
        self.navigation.setObjectName("navigation")
        layout.addWidget(self.navigation)

        self.pages = QStackedWidget(root)
        self.pages.setObjectName("pages")
        layout.addWidget(self.pages, 1)

        self._build_meetings_page()
        self._build_actions_page()
        self._build_search_page()
        self._build_configuration_page()
        self._build_reports_page()
        self._build_dashboard_page()

        self.navigation.currentRowChanged.connect(self.pages.setCurrentIndex)
        self.navigation.currentRowChanged.connect(self._on_navigation)
        self.navigation.setCurrentRow(0)
        self.setCentralWidget(root)
        self.statusBar().showMessage("Week 8 — task management and reporting")
        self._set_ai_ready(False)
        QApplication.instance().installEventFilter(self)

    @staticmethod
    def _page(title: str, description: str):
        page = QWidget()
        layout = QVBoxLayout(page)
        heading = QLabel(title)
        heading.setObjectName("page_title")
        heading.setStyleSheet("font-size: 22px; font-weight: 600;")
        note = QLabel(description)
        note.setWordWrap(True)
        layout.addWidget(heading)
        layout.addWidget(note)
        return page, layout

    def _build_meetings_page(self):
        page, layout = self._page(SECTIONS[0], DESCRIPTIONS[0])
        controls = QHBoxLayout()
        self.import_button = QPushButton("Import Transcript")
        self.import_button.clicked.connect(self._import_transcript)
        self.process_button = QPushButton("Process Selected Meeting")
        self.process_button.clicked.connect(self._process_meeting)
        controls.addWidget(self.import_button)
        controls.addWidget(self.process_button)
        layout.addLayout(controls)
        self._button_row(layout, (("Copy Brief",lambda: self._export_brief("clipboard")),
                                  ("Brief Markdown",lambda: self._export_brief("markdown")),
                                  ("Brief PDF",lambda: self._export_brief("pdf")),
                                  ("Delete Meeting",self._delete_selected_meeting)))
        self.meeting_status = QLabel("Select a meeting or import a transcript.")
        self.meeting_status.setWordWrap(True)
        layout.addWidget(self.meeting_status)
        self.meetings_list = QListWidget()
        self.meetings_list.currentItemChanged.connect(self._show_selected_meeting)
        layout.addWidget(self.meetings_list, 1)
        self.preview_file_label = QLabel("Original transcript")
        layout.addWidget(self.preview_file_label)
        self.transcript_preview = QPlainTextEdit()
        self.transcript_preview.setReadOnly(True)
        layout.addWidget(self.transcript_preview, 2)
        layout.addWidget(QLabel("Extracted information and supporting evidence"))
        self.meeting_results = QPlainTextEdit()
        self.meeting_results.setReadOnly(True)
        layout.addWidget(self.meeting_results, 2)
        self.pages.addWidget(page)
        self._refresh_meetings()

    def _build_actions_page(self):
        page, layout = self._page(SECTIONS[1], DESCRIPTIONS[1])
        self.action_summary = QLabel("Database statistics have not been checked.")
        self.refresh_summary_button = QPushButton("Refresh Database Summary")
        self.refresh_summary_button.clicked.connect(self._refresh_summary)
        layout.addWidget(self.action_summary)
        layout.addWidget(self.refresh_summary_button)
        filters = QFormLayout()
        self.action_filter = QComboBox()
        self.action_filter.addItems(["All", "open", "in_progress", "blocked", "completed"])
        filters.addRow("Status", self.action_filter)
        self.action_fields = {}
        for name in ("description", "owner", "source_filename", "due_date"):
            field = QLineEdit()
            field.setPlaceholderText("Contains text")
            filters.addRow(name.replace("_", " ").title(), field)
            self.action_fields[name] = field
            field.textChanged.connect(self._refresh_actions)
        self.action_filter.currentTextChanged.connect(self._refresh_actions)
        self.action_project, self.action_sprint = QComboBox(), QComboBox()
        filters.addRow("Project", self.action_project)
        filters.addRow("Sprint", self.action_sprint)
        self.action_project.currentIndexChanged.connect(self._refresh_actions)
        self.action_sprint.currentIndexChanged.connect(self._refresh_actions)
        layout.addLayout(filters)
        self.actions_list = QTreeWidget()
        self.actions_list.setHeaderLabels(["Task / Subtask","Status","Owner","Deadline","Project","Sprint","Origin","Children done"])
        self.actions_list.setColumnWidth(0,260)
        self.actions_list.itemActivated.connect(self._navigate_to_action)
        layout.addWidget(self.actions_list,1)
        controls = QHBoxLayout()
        for label, status in (("Complete", "completed"), ("Reopen / Open", "open"), ("In Progress", "in_progress"), ("Blocked", "blocked")):
            button = QPushButton(label)
            button.clicked.connect(lambda checked=False, s=status: self._change_action(s))
            controls.addWidget(button)
        history = QPushButton("Status History")
        history.clicked.connect(self._show_action_history)
        controls.addWidget(history)
        layout.addLayout(controls)
        self._build_task_management_controls(layout)
        self.task_notes = QPlainTextEdit()
        self.task_notes.setReadOnly(True)
        self.task_notes.setMaximumHeight(100)
        layout.addWidget(QLabel("Selected task — progress and planned next steps"))
        layout.addWidget(self.task_notes)
        self.actions_list.currentItemChanged.connect(self._show_task_notes)
        layout.addWidget(QLabel("Expand parents to see subtasks. Double-click an extracted action to inspect its source evidence."))
        self.pages.addWidget(page)

    def _build_search_page(self):
        page, layout = self._page(SECTIONS[2], DESCRIPTIONS[2])
        self.history_query = QLineEdit()
        self.history_query.setPlaceholderText("Ask about previous meetings")
        layout.addWidget(self.history_query)
        self.history_mode = QComboBox()
        self.history_mode.addItem("Lexical — keyword matching", "lexical")
        self.history_mode.addItem("Dense — semantic similarity", "dense")
        self.history_mode.setCurrentIndex(1 if settings().value("history/default_mode", "lexical") == "dense" else 0)
        layout.addWidget(QLabel("Retrieval method (this search)"))
        layout.addWidget(self.history_mode)
        save_default = QPushButton("Save selected retrieval as default")
        def save_retrieval():
            prefs = settings()
            prefs.setValue("history/default_mode", self.history_mode.currentData())
            prefs.sync()
            self.default_retrieval.setCurrentIndex(self.history_mode.currentIndex())
            self.history_status.setText("Default retrieval saved." if prefs.status() == prefs.Status.NoError else "Unable to save retrieval preference.")
        save_default.clicked.connect(save_retrieval)
        layout.addWidget(save_default)
        self.history_button = QPushButton("Search and Answer")
        self.history_button.clicked.connect(self._search_history)
        self.history_query.returnPressed.connect(self._search_history)
        layout.addWidget(self.history_button)
        self.history_status = QLabel("Lexical needs no embedding model. Dense starts a local embedding server automatically.")
        self.history_status.setWordWrap(True)
        layout.addWidget(self.history_status)
        self.history_results = QPlainTextEdit()
        self.history_results.setReadOnly(True)
        layout.addWidget(self.history_results, 1)
        self.history_sources = QListWidget()
        self.history_sources.itemActivated.connect(self._navigate_history_source)
        layout.addWidget(QLabel("Open a source passage to inspect its original transcript."))
        layout.addWidget(self.history_sources)
        self.pages.addWidget(page)

    def _search_history(self):
        if self._closing or not self.history_button.isEnabled():
            return
        query = self.history_query.text().strip()
        if not query:
            self.history_status.setText("Enter a question first.")
            return
        path = self.database_input.text()
        endpoint = self.llm_url_input.text()
        model = self.llm_model_input.text()
        mode = self.history_mode.currentData()
        embedding_file = self.embedding_path_input.text().strip()
        binary = self.binary_input.text().strip()
        self.history_results.clear()
        self.history_sources.clear()
        ready = self._managed_model_ready
        def operation():
            recorded = task_lookup(path, query)
            if recorded is not None:
                return recorded
            if not ready:
                raise RuntimeError("Start the local generation model for transcript questions. Recorded task assignment searches work without AI.")
            if mode == "lexical":
                return conservative_question_answer(query, answer_history(path, query, endpoint, model))
            with evaluation_runtime("http://127.0.0.1:8081/v1", "",
                    binary=binary, model_file=embedding_file, embedding=True) as runtime:
                return conservative_question_answer(query, answer_history(path, query, endpoint, model,
                    embedding_url=runtime["url"], embedding_model=runtime["model"]))
        def show(result):
            self.history_status.setText(f"Retrieval: {result['mode']}; {len(result['sources'])} passages.")
            lines = [result["answer"]]
            if result["sources"]:
                lines.extend(["", "Retrieved source passages:"])
            for source in result["sources"]:
                lines.extend([f"[{source['citation']}] {source['title']} | meeting {source['meeting_id']} | characters {source['start_char']}–{source['end_char']}", source["content"], ""])
            self.history_results.setPlainText("\n".join(lines))
            for source in result["sources"]:
                item = QListWidgetItem(f"[{source['citation']}] {source['title']} — passage {source['chunk_index'] + 1}")
                item.setData(Qt.ItemDataRole.UserRole, {**source, "database_path": str(Path(path).expanduser().resolve())})
                self.history_sources.addItem(item)
        self._run_operation(operation, self.history_button, self.history_status, show)
        if mode == "dense":
            self.history_status.setText("Starting local embedding model and searching…")

    def _navigate_history_source(self, item):
        source = item.data(Qt.ItemDataRole.UserRole)
        path = self.database_input.text()
        if str(Path(path).expanduser().resolve()) != source["database_path"]:
            self.history_status.setText("Database changed. Repeat the search.")
            return
        try:
            transcript = get_meeting(path, source["meeting_id"])["transcript_text"]
            start, end = source["start_char"], source["end_char"]
            if transcript[start:end] != source["content"]:
                raise ValueError("Source changed. Repeat the search.")
            self.navigation.setCurrentRow(0)
            self._refresh_meetings(source["meeting_id"])
            # QTextCursor uses UTF-16 code units rather than Python code points.
            cursor = self.transcript_preview.textCursor()
            cursor.setPosition(len(transcript[:start].encode("utf-16-le")) // 2)
            cursor.setPosition(len(transcript[:end].encode("utf-16-le")) // 2, cursor.MoveMode.KeepAnchor)
            self.transcript_preview.setTextCursor(cursor)
            self.transcript_preview.ensureCursorVisible()
        except Exception as error:
            self.history_status.setText(str(error))
            self.navigation.setCurrentRow(2)

    def _build_configuration_page(self):
        page, layout = self._page(SECTIONS[3], DESCRIPTIONS[3])

        database_group = QGroupBox("SQLite database")
        db_layout = QVBoxLayout(database_group)
        db_row = QHBoxLayout()
        self.database_input = QLineEdit(str(database_path()))
        self.database_input.setObjectName("database_path")
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._choose_database_path)
        db_row.addWidget(self.database_input, 1)
        db_row.addWidget(browse)
        db_layout.addLayout(db_row)
        controls = QHBoxLayout()
        self.initialize_database_button = QPushButton("Initialize / Check Schema")
        self.initialize_database_button.clicked.connect(self._initialize_database)
        self.test_database_button = QPushButton("Test Database")
        self.test_database_button.clicked.connect(self._test_database)
        controls.addWidget(self.initialize_database_button)
        controls.addWidget(self.test_database_button)
        controls.addStretch()
        db_layout.addLayout(controls)
        self.database_status = QLabel("Database not tested.")
        self.database_status.setWordWrap(True)
        self.database_status.setObjectName("database_status")
        db_layout.addWidget(self.database_status)
        layout.addWidget(database_group)

        llm_group = QGroupBox("Local language model (OpenAI-compatible API)")
        llm_layout = QVBoxLayout(llm_group)
        llm_form = QFormLayout()
        self.llm_url_input = QLineEdit(llm_url())
        self.llm_url_input.setObjectName("llm_url")
        self.llm_model_input = QLineEdit(llm_model())
        self.llm_model_input.setPlaceholderText("Blank = first model advertised by server")
        self.llm_model_input.setObjectName("llm_model")
        llm_form.addRow("Base URL:", self.llm_url_input)
        llm_form.addRow("Model ID:", self.llm_model_input)
        llm_layout.addLayout(llm_form)
        self.test_llm_button = QPushButton("Test LLM Response")
        self.test_llm_button.clicked.connect(self._test_llm)
        self.test_llm_button.setEnabled(False)
        self.test_llm_button.setToolTip("Start llama.cpp and wait for the model to load before testing")
        llm_layout.addWidget(self.test_llm_button)
        self.llm_status = QLabel("LLM not tested.")
        self.llm_status.setWordWrap(True)
        self.llm_status.setObjectName("llm_status")
        llm_layout.addWidget(self.llm_status)
        layout.addWidget(llm_group)
        runtime = QGroupBox("Managed local llama.cpp and GGUF")
        runtime_layout = QVBoxLayout(runtime)
        paths = QFormLayout()
        self.binary_input = QLineEdit(binary_path())
        self.binary_input.setObjectName("llama_binary")
        self.model_path_input = QLineEdit(model_path())
        self.model_path_input.setObjectName("model_path")
        paths.addRow("llama-server:", self.binary_input)
        paths.addRow("GGUF file:", self.model_path_input)
        runtime_layout.addLayout(paths)
        buttons = QHBoxLayout()
        browse_binary = QPushButton("Browse Binary…")
        browse_binary.clicked.connect(self._browse_binary)
        browse_model = QPushButton("Browse GGUF…")
        browse_model.clicked.connect(self._browse_model)
        self.check_files_button = QPushButton("Refresh Local Files")
        self.check_files_button.clicked.connect(self._check_local_files)
        for button in (browse_binary, browse_model, self.check_files_button):
            buttons.addWidget(button)
        runtime_layout.addLayout(buttons)
        self.file_status = QLabel("Files not yet checked")
        runtime_layout.addWidget(self.file_status)
        operations = QHBoxLayout()
        self.start_llama_button = QPushButton("Start llama.cpp")
        self.start_llama_button.clicked.connect(self._start_llama)
        self.stop_llama_button = QPushButton("Stop Managed Server")
        self.stop_llama_button.clicked.connect(self._stop_llama)
        self.stop_llama_button.setEnabled(False)
        operations.addWidget(self.start_llama_button)
        operations.addWidget(self.stop_llama_button)
        self.restart_button = QPushButton('Restart Managed Server')
        self.restart_button.clicked.connect(self._restart_llama)
        operations.addWidget(self.restart_button)
        runtime_layout.addLayout(operations)
        self.runtime_status = QLabel("No managed llama.cpp process running")
        self.runtime_status.setWordWrap(True)
        runtime_layout.addWidget(self.runtime_status)
        layout.addWidget(runtime)


        retrieval_group = QGroupBox("Historical retrieval")
        retrieval_form = QFormLayout(retrieval_group)
        self.default_retrieval = QComboBox()
        self.default_retrieval.addItem("Lexical", "lexical")
        self.default_retrieval.addItem("Dense", "dense")
        self.default_retrieval.setCurrentIndex(self.history_mode.currentIndex())
        from meeting_to_action.configuration import _asset_path
        default_embedding = default_models_dir() / "bge-small-en-v1.5-q8_0.gguf"
        saved_embedding = str(settings().value("history/embedding_path", str(default_embedding)))
        self.embedding_path_input = QLineEdit(_asset_path(saved_embedding, "model", default_embedding))
        browse_embedding = QPushButton("Browse embedding GGUF…")
        def choose_embedding():
            filename, _ = QFileDialog.getOpenFileName(self, "Select embedding GGUF", self.embedding_path_input.text(), "GGUF (*.gguf)")
            if filename:
                self.embedding_path_input.setText(filename)
        browse_embedding.clicked.connect(choose_embedding)
        retrieval_form.addRow("Default method:", self.default_retrieval)
        retrieval_form.addRow("Embedding GGUF:", self.embedding_path_input)
        retrieval_form.addRow(browse_embedding)
        retrieval_form.addRow(QLabel("Dense starts port 8081 on demand and stops after each search."))
        layout.addWidget(retrieval_group)

        self.save_button = QPushButton("Save Configuration")
        self.save_button.clicked.connect(self._save_configuration)
        layout.addWidget(self.save_button)
        layout.addStretch()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(page)
        self.pages.addWidget(scroll)

    def _run_operation(self, operation, button: QPushButton, label: QLabel, success):
        if self._closing or not button.isEnabled():
            return
        button.setEnabled(False)
        label.setText("Checking…")
        worker = OperationThread(operation, self)
        self._workers.append(worker)

        def finished(result, error):
            if self._closing:
                return
            button.setEnabled(True)
            if button in (self.test_llm_button, self.process_button):
                button.setEnabled(self._managed_model_ready)
            if error is not None:
                label.setText("Failed: " + error)
                self.statusBar().showMessage("Operation failed")
            else:
                success(result)
        worker.result_ready.connect(finished)
        worker.finished.connect(lambda: self._worker_done(worker))
        worker.finished.connect(worker.deleteLater)
        worker.start()

    def _choose_database_path(self):
        filename, _ = QFileDialog.getSaveFileName(
            self, "Choose SQLite Database", self.database_input.text(), "SQLite (*.sqlite3 *.db)"
        )
        if filename:
            self.database_input.setText(filename)
            self.database_status.setText("Path changed — retest")
            self.action_summary.setText("Path changed — refresh summary")
            self._refresh_actions()

    def _save_configuration(self):
        from meeting_to_action.llm_health import normalized_local_base_url
        from meeting_to_action.configuration import portable_path
        try:
            normalized_local_base_url(self.llm_url_input.text())
            if not self.database_input.text().strip():
                raise ValueError("Database path cannot be empty.")
            saved = settings()
            saved.setValue("database/path", portable_path(self.database_input.text().strip()))
            saved.setValue("llm/base_url", self.llm_url_input.text().strip())
            saved.setValue("llm/model_id", self.llm_model_input.text().strip())
            saved.setValue("llm/model_path", portable_path(self.model_path_input.text().strip()))
            saved.setValue("llm/binary_path", portable_path(self.binary_input.text().strip()))
            saved.setValue("history/default_mode", self.default_retrieval.currentData())
            saved.setValue("history/embedding_path", portable_path(self.embedding_path_input.text().strip()))
            saved.sync()
            if saved.status() != saved.Status.NoError:
                raise RuntimeError("Unable to save application preferences.")
            self.history_mode.setCurrentIndex(self.default_retrieval.currentIndex())
            self.statusBar().showMessage("Configuration saved")
        except (ValueError, RuntimeError) as error:
            QMessageBox.warning(self, "Invalid configuration", str(error))

    def _initialize_database(self):
        path = self.database_input.text().strip()
        self._run_operation(
            lambda: initialize_database(path),
            self.initialize_database_button,
            self.database_status,
            lambda result: self._database_initialized(result),
        )

    def _test_database(self):
        path = self.database_input.text().strip()

        def show(result):
            self.database_status.setText(
                f"Connected • schema v{result['schema_version']} • "
                f"{result['tables']} tables • integrity and write test passed"
            )
            self.action_summary.setText(
                f"Meetings: {result['counts']['meetings']}   "
                f"Decisions: {result['counts']['decisions']}   "
                f"Actions: {result['counts']['action_items']}   "
                f"Open: {result['counts']['open_actions']}"
            )
        self._run_operation(
            lambda: database_health(path),
            self.test_database_button, self.database_status, show,
        )

    def _refresh_summary(self):
        path = self.database_input.text().strip()

        def show(result):
            counts = result["counts"]
            self.action_summary.setText(
                f"Meetings: {counts['meetings']}   Decisions: {counts['decisions']}   "
                f"Actions: {counts['action_items']}   Open: {counts['open_actions']}"
            )
        self._run_operation(
            lambda: database_health(path), self.refresh_summary_button, self.action_summary, show
        )

    def _test_llm(self):
        if not self._managed_model_ready or self.llama_process.state() == QProcess.ProcessState.NotRunning:
            self.llm_status.setText("Start llama.cpp and wait until the model is ready before testing")
            self.test_llm_button.setEnabled(False)
            return
        base, model = self.llm_url_input.text(), self.llm_model_input.text()
        self._run_operation(
            lambda: test_llm(base, model),
            self.test_llm_button,
            self.llm_status,
            lambda result: self.llm_status.setText(
                f"Responding • model: {result['model']} • reply: {result['response']}"
            ),
        )

    def _on_navigation(self, index):
        if index == 0:
            self._refresh_meetings()
        elif index == 1:
            self._refresh_summary()
            self._refresh_actions()
        elif index == 3:
            self._check_local_files()
        elif index == 4:
            self._refresh_report_filters()
        elif index == 5:
            self._refresh_dashboard()

    def _database_initialized(self, path):
        self.database_status.setText(f"Initialized {path}; verifying…")
        self._test_database()

    def _browse_binary(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select llama-server", self.binary_input.text())
        if path:
            self.binary_input.setText(path)
            self._check_local_files()

    def _browse_model(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose local GGUF", self.model_path_input.text(), "GGUF (*.gguf)"
        )
        if path:
            self.model_path_input.setText(path)
            self._check_local_files()

    def _check_local_files(self):
        result = runtime_status(self.model_path_input.text(), self.binary_input.text())
        binary = "found" if result["binary_available"] else "MISSING"
        model = "found" if result["model_available"] else "MISSING"
        self.file_status.setText(
            "llama-server: " + binary + " | GGUF: " + model +
            " (" + str(result["model_size_mb"]) + " MB)" +
            "".join("\n" + result[key] for key in ("binary_error", "model_error") if result.get(key))
        )

    def _set_ai_ready(self, ready):
        self._managed_model_ready = ready
        for button in (self.test_llm_button, self.process_button):
            button.setEnabled(ready and not self._closing)
        if not self._closing and not self._workers:
            self.history_button.setEnabled(True)
            self.import_button.setEnabled(True)

    def _show_progress(self, title, message):
        self._hide_progress()
        dialog = LifecycleProgress(self)
        dialog.setWindowTitle(title)
        dialog.setWindowModality(Qt.WindowModality.ApplicationModal)
        dialog.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.CustomizeWindowHint | Qt.WindowType.WindowTitleHint)
        layout = QVBoxLayout(dialog)
        self._progress_label = QLabel(message)
        self._progress_label.setWordWrap(True)
        layout.addWidget(self._progress_label)
        dialog.resize(450, 120)
        self._progress = dialog
        dialog.show()

    def _hide_progress(self):
        if self._progress is not None:
            self._progress.hide()
            self._progress.deleteLater()
            self._progress = None

    def _start_llama(self):
        from urllib.parse import urlsplit
        if self._closing or self._stopping or self.llama_process.state() != QProcess.ProcessState.NotRunning:
            return
        self._set_ai_ready(False)
        self._startup_error = None
        try:
            found = runtime_status(self.model_path_input.text(), self.binary_input.text())
            if not (found["binary_available"] and found["model_available"]):
                raise ValueError("\n".join(found[key] for key in ("binary_error", "model_error") if found.get(key)) or "Missing llama-server executable or GGUF model. Check Configuration.")
            base = normalized_local_base_url(self.llm_url_input.text())
            parts = urlsplit(base)
            if parts.hostname not in ("localhost", "127.0.0.1"):
                raise ValueError("Managed server requires IPv4 localhost.")
            port = parts.port
            with socket.socket() as probe:
                # Allow rebinding after a previous connection enters TIME_WAIT.
                # An active listening socket still prevents this bind.
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                probe.bind(("127.0.0.1", port))
            model = Path(self.model_path_input.text()).expanduser()
        except (ValueError, OSError) as error:
            self._offer_start_error(str(error))
            return
        self._generation += 1
        self._loaded_name = model.name
        self._endpoint = "http://127.0.0.1:" + str(port) + "/v1"
        self._log = ""
        self.start_llama_button.setEnabled(False)
        self.stop_llama_button.setEnabled(True)
        self._show_progress("Starting llama-server",
                            f"Loading model: {model.name}\nServer: {self._endpoint}\nStarting process…")
        self.runtime_status.setText("Starting " + model.name)
        self.llama_process.start(str(Path(self.binary_input.text()).expanduser()),
            server_arguments(model, port, model.name))

    def _llama_started(self):
        if self._stopping or self._closing:
            self.llama_process.terminate()
            return
        self._progress_label.setText(f"Loading model: {self._loaded_name}\nServer: {self._endpoint}\nWaiting for model initialization…")
        generation = self._generation
        endpoint, model = self._endpoint, self._loaded_name
        worker = OperationThread(lambda: wait_for_local_model(endpoint, model, timeout=90), self)
        self._workers.append(worker)
        def ready(loaded, error):
            if generation != self._generation or self._closing or self._stopping:
                return
            if self.llama_process.state() != QProcess.ProcessState.Running:
                return
            if error:
                self._startup_error = error
                self._stop_llama()
                return
            self.llm_model_input.setText(loaded)
            self.llm_url_input.setText(endpoint)
            self.runtime_status.setText("Ready: " + loaded)
            self.llm_status.setText("Model loaded.")
            self._set_ai_ready(True)
            self._hide_progress()
        worker.result_ready.connect(ready)
        worker.finished.connect(lambda: self._worker_done(worker))
        worker.finished.connect(worker.deleteLater)
        worker.start()

    def _worker_done(self, worker):
        if worker in self._workers:
            self._workers.remove(worker)
        self._finish_close()

    def _drain_log(self):
        self._log = (self._log + bytes(self.llama_process.readAllStandardOutput()).decode("utf-8", errors="replace"))[-4000:]

    def _offer_start_error(self, message):
        self._hide_progress()
        self.runtime_status.setText(message)
        self.start_llama_button.setEnabled(True)
        self.stop_llama_button.setEnabled(False)
        if self._closing:
            self._finish_close()
            return
        box = QMessageBox(self)
        box.setWindowTitle("Local server unavailable")
        box.setText(message)
        retry = box.addButton("Retry", QMessageBox.ButtonRole.AcceptRole)
        config = box.addButton("Configuration", QMessageBox.ButtonRole.ActionRole)
        box.addButton("Continue without AI", QMessageBox.ButtonRole.RejectRole)
        def chosen(button):
            if button == retry:
                QTimer.singleShot(0, self._start_llama)
            elif button == config:
                self.navigation.setCurrentRow(3)
        box.buttonClicked.connect(chosen)
        box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        box.open()

    def _restart_llama(self):
        if self._closing or self._stopping:
            return
        if self.llama_process.state() == QProcess.ProcessState.NotRunning:
            self._start_llama()
        else:
            self._restart = True
            self._stop_llama()

    def _stop_llama(self):
        if self._stopping:
            return
        self._generation += 1
        self._set_ai_ready(False)
        if self.llama_process.state() == QProcess.ProcessState.NotRunning:
            self._finish_close()
            return
        self._stopping = True
        self._show_progress("Shutting down llama-server",
                            f"Model: {self._loaded_name}\nWaiting for server termination…")
        self.start_llama_button.setEnabled(False)
        self.stop_llama_button.setEnabled(False)
        self._kill_timer.start(5000)
        self.llama_process.terminate()

    def _force_stop(self):
        if self._stopping and self.llama_process.state() != QProcess.ProcessState.NotRunning:
            self._progress_label.setText(f"Model: {self._loaded_name}\nGraceful timeout; forcing termination…")
            self.llama_process.kill()

    def _llama_error(self, error):
        if error == QProcess.ProcessError.FailedToStart:
            self._kill_timer.stop()
            self._stopping = False
            self._set_ai_ready(False)
            self._offer_start_error(self.llama_process.errorString())

    def _llama_finished(self, code, status):
        was_stopping = self._stopping
        self._stopping = False
        self._generation += 1
        self._kill_timer.stop()
        self._drain_log()
        self._set_ai_ready(False)
        if self._closing:
            if self._progress is not None:
                self._progress_label.setText(
                    f"Model: {self._loaded_name}\nServer terminated. Finishing application shutdown…")
            elif self._workers:
                self._show_progress("Closing application", "Waiting for active operations to finish…")
        else:
            self._hide_progress()
        self.start_llama_button.setEnabled(not self._closing)
        self.stop_llama_button.setEnabled(False)
        self.runtime_status.setText(f"Managed server exited ({code})")
        if self._closing:
            self._finish_close()
        elif self._startup_error or not was_stopping:
            error, self._startup_error = self._startup_error or self._log or "Unexpected server exit", None
            self._restart = False
            self._offer_start_error(error)
        elif self._restart:
            self._restart = False
            QTimer.singleShot(0, self._start_llama)

    def eventFilter(self, watched, event):
        if watched is QApplication.instance() and event.type() == QEvent.Type.Quit and not self._allow_close:
            self.close()
            return True
        return super().eventFilter(watched, event)

    def _finish_close(self):
        if not self._closing or self._allow_close or self._workers or self.llama_process.state() != QProcess.ProcessState.NotRunning:
            return
        self._allow_close = True
        QTimer.singleShot(0, self.close)

    def closeEvent(self, event):
        if self._allow_close:
            self._hide_progress()
            super().closeEvent(event)
            return
        event.ignore()
        if self._closing:
            return
        self._closing = True
        self._restart = False
        self._set_ai_ready(False)
        self.centralWidget().setEnabled(False)
        self._stop_llama()
        if self._workers and self.llama_process.state() == QProcess.ProcessState.NotRunning:
            self._show_progress("Closing application", "Waiting for active operations to finish…")
        self._finish_close()

    def _unused_preview_transcript(self):
        filename, _ = QFileDialog.getOpenFileName(
            self, "Choose plain-text transcript", "", "Text transcripts (*.txt)"
        )
        if not filename:
            return
        try:
            raw = Path(filename).read_text(encoding="utf-8-sig")
        except (OSError, UnicodeError) as error:
            QMessageBox.warning(self, "Unable to read transcript", str(error))
            return
        self.preview_file_label.setText(Path(filename).name)
        self.transcript_preview.setPlainText(raw)
        self.statusBar().showMessage(f"Previewing {len(raw)} characters; not imported")

    def _refresh_meetings(self, select_id=None):
        self.meetings_list.blockSignals(True)
        self.meetings_list.clear()
        try:
            path = self.database_input.text() if hasattr(self, "database_input") else database_path()
            if Path(path).is_file():
                for meeting in list_meetings(path):
                    label = f"{meeting['source_filename']} — {meeting['status']}"
                    item = QListWidgetItem(label)
                    item.setData(Qt.ItemDataRole.UserRole, meeting["id"])
                    self.meetings_list.addItem(item)
                    if meeting["id"] == select_id:
                        self.meetings_list.setCurrentItem(item)
        except Exception as error:
            self.meeting_status.setText("Unable to list meetings: " + str(error))
        finally:
            self.meetings_list.blockSignals(False)
        if select_id:
            self._show_selected_meeting()

    def _show_selected_meeting(self, *_):
        item = self.meetings_list.currentItem()
        if item is None:
            return
        try:
            meeting_id = item.data(Qt.ItemDataRole.UserRole)
            path = self.database_input.text()
            record = get_meeting(path, meeting_id)
            self.preview_file_label.setText(record["source_filename"] or record["title"])
            self.transcript_preview.setPlainText(record["transcript_text"])
            outputs = get_extraction(path, meeting_id)
            lines = []
            for kind in ("decisions", "action_items", "blockers", "unresolved_questions"):
                lines.append(kind.replace("_", " ").title() + ":")
                for entry in outputs[kind]:
                    description = entry.get("statement") or entry.get("description") or entry.get("question")
                    detail = ""
                    if kind == "action_items":
                        detail = f" | owner: {entry['owner'] or 'unassigned'} | due: {entry['due_date'] or 'unspecified'}"
                    lines.append(f" • {description}{detail}")
                    lines.append(f"   Evidence: {entry.get('quotation') or '(none)'}")
                if not outputs[kind]:
                    lines.append(" (none)")
                lines.append("")
            self.meeting_results.setPlainText("\n".join(lines))
        except Exception as error:
            self.meeting_status.setText("Unable to display meeting: " + str(error))

    def _import_transcript(self):
        filename, _ = QFileDialog.getOpenFileName(
            self, "Import transcript", "", "Transcripts (*.txt *.docx *.pdf)"
        )
        if not filename:
            return
        path = self.database_input.text()
        def operation():
            transcript = read_transcript(filename)
            initialize_database(path)
            return import_meeting(path, transcript)
        def show(result):
            meeting_id, created = result
            self.meeting_status.setText("Imported meeting" if created else "Already imported — showing existing meeting")
            self._refresh_meetings(meeting_id)
        self._run_operation(operation, self.import_button, self.meeting_status, show)

    def _process_meeting(self):
        item = self.meetings_list.currentItem()
        if item is None:
            self.meeting_status.setText("Select an imported meeting first.")
            return
        if not self._managed_model_ready or self.llama_process.state() == QProcess.ProcessState.NotRunning:
            self.meeting_status.setText("Start the managed local model and wait until ready.")
            return
        path = self.database_input.text()
        meeting_id = item.data(Qt.ItemDataRole.UserRole)
        endpoint = self.llm_url_input.text()
        model = self.llm_model_input.text()
        def operation():
            record = get_meeting(path, meeting_id)
            set_processing_status(path, meeting_id, "processing", model)
            try:
                result = extract_meeting(record["transcript_text"], endpoint, model)
                save_extraction(path, meeting_id, result)
                return result
            except Exception as error:
                set_processing_status(path, meeting_id, "error", model, str(error))
                raise
        def show(result):
            status = "completed" if not result["rejected"] else "partial"
            self._refresh_meetings(meeting_id)
            self.meeting_status.setText(
                f"Extraction {status} using {result['model']}; "
                f"{len(result['rejected'])} unsupported/invalid items."
                + (f" {result['segments']} segments. Review cross-segment context." if result.get("segments") else "")
            )
            self._refresh_actions()
        self._run_operation(operation, self.process_button, self.meeting_status, show)

    def _refresh_actions(self, *_):
        try:
            self._refresh_task_tree()
        except Exception as error:
            self.action_summary.setText("Unable to load actions; initialize/check the schema if needed: " + str(error))

    def _selected_action(self):
        item = self.actions_list.currentItem()
        if item is None:
            raise ValueError("Select an action first.")
        action = item.data(0,Qt.ItemDataRole.UserRole)
        if action["database_path"] != str(Path(self.database_input.text()).expanduser().resolve()):
            raise ValueError("Database changed; refresh actions.")
        return action

    def _change_action(self, status):
        try:
            action = self._selected_action()
            note, accepted = QInputDialog.getText(self, "Change action status", "Optional note:")
            if not accepted:
                return
            path=action["database_path"]
            try:
                changed=change_action_status(path,action["id"],status,note.strip() or None)
            except ValueError as error:
                if "explicit override required" not in str(error):
                    raise
                answer=QMessageBox.question(self,"Confirm completion override",str(error)+". Continue anyway?",
                           QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
                if answer!=QMessageBox.StandardButton.Yes:
                    return
                changed=change_action_status(path,action["id"],status,note.strip() or None,override=True)
            if changed and status=="completed" and action["parent_id"]:
                done,total=tasks.child_progress(path,action["parent_id"])
                parent=next((t for t in list_action_items(path) if t["id"]==action["parent_id"]),None)
                if total and done==total and parent and parent["status"]!="completed":
                    answer=QMessageBox.question(self,"All subtasks complete",
                        "All subtasks are complete. Confirm completion of the parent task?",
                        QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,QMessageBox.StandardButton.No)
                    if answer==QMessageBox.StandardButton.Yes:
                        change_action_status(path,parent["id"],"completed","Parent completion explicitly confirmed after subtasks")
            self._refresh_actions()
        except Exception as error:
            QMessageBox.warning(self, "Action status", str(error))

    def _show_action_history(self):
        try:
            action = self._selected_action()
            events = action_history(action["database_path"], action["id"])
            lines = [f"Completed: {action['completed_at'] or 'Not completed'}"]
            audit=[(e["changed_at"],f"{e['old_status']} → {e['new_status']} | {e['note'] or ''}") for e in events]
            audit.extend((n["created_at"],f"{n['kind'].title()}: {n['note']}") for n in tasks.progress_notes(action["database_path"],action["id"]))
            lines.extend(f"{stamp} UTC: {detail}" for stamp,detail in sorted(audit,key=lambda x:x[0]))
            QMessageBox.information(self, "Action status and progress history", "\n".join(lines))
        except Exception as error:
            QMessageBox.warning(self, "Action history", str(error))

    def _navigate_to_action(self, item, *_):
        action = item.data(0,Qt.ItemDataRole.UserRole)
        if not action.get("meeting_id"):
            self.action_summary.setText("No source meeting for this manual or detached task.")
            return
        if action["database_path"] != str(Path(self.database_input.text()).expanduser().resolve()):
            self.action_summary.setText("Database changed; refresh actions.")
            return
        self.navigation.setCurrentRow(0)
        self._refresh_meetings(action["meeting_id"])
        if action.get("start_char") is not None:
            cursor = self.transcript_preview.textCursor()
            transcript = self.transcript_preview.toPlainText()
            start, end = action["start_char"], action["end_char"]
            if transcript[start:end] != action["quotation"]:
                return
            cursor.setPosition(len(transcript[:start].encode("utf-16-le")) // 2)
            cursor.setPosition(len(transcript[:end].encode("utf-16-le")) // 2, cursor.MoveMode.KeepAnchor)
            self.transcript_preview.setTextCursor(cursor)
            self.transcript_preview.ensureCursorVisible()
