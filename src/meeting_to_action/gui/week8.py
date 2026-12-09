"""Week 8 desktop controls; keep domain logic in tasks and reporting modules."""
from datetime import date, timedelta
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextDocument, QFont, QPageSize
from PySide6.QtPrintSupport import QPrinter
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMessageBox, QPlainTextEdit,
    QPushButton, QTreeWidgetItem, QVBoxLayout,
)

from meeting_to_action.storage import list_action_items
from meeting_to_action import tasks, reporting


REPORT_KINDS = ("Daily standup", "Weekly status", "Sprint standup", "Sprint progress",
                "Sprint review", "Custom date range")


def write_pdf(path, content):
    """Render plain text locally; avoid external Markdown/HTML resources."""
    printer = QPrinter(QPrinter.PrinterMode.HighResolution)
    printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
    printer.setOutputFileName(str(path))
    printer.setPageSize(QPageSize(QPageSize.PageSizeId.Letter))
    doc = QTextDocument()
    doc.setDefaultFont(QFont("Helvetica", 10))
    doc.setPlainText(content)
    doc.print_(printer)
    if not Path(path).is_file() or Path(path).stat().st_size == 0:
        raise OSError("PDF output was not created")


class Week8Mixin:
    """Extends MainWindow without coupling storage or reporting to Qt."""

    def _path(self):
        return self.database_input.text().strip()

    def _button_row(self, layout, entries):
        row = QHBoxLayout()
        for label, action in entries:
            button = QPushButton(label)
            button.clicked.connect(action)
            row.addWidget(button)
        row.addStretch()
        layout.addLayout(row)

    def _form(self, title, fields):
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        dialog.setMinimumWidth(480)
        layout = QVBoxLayout(dialog)
        form = QFormLayout()
        for label, widget in fields:
            form.addRow(label, widget)
        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        try:
            return dialog.exec() == QDialog.DialogCode.Accepted
        finally:
            # Callers read field values after exec returns. Transfer ownership
            # before the local dialog wrapper can destroy its child widgets.
            for _, widget in fields:
                form.removeWidget(widget)
                widget.setParent(None)
            dialog.deleteLater()

    @staticmethod
    def _fill_combo(combo, values, label, selected=None):
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(label, None)
        for value in values:
            combo.addItem(value["name"], value["id"])
        index = combo.findData(selected)
        combo.setCurrentIndex(index if index >= 0 else 0)
        combo.blockSignals(False)

    def _project_sprint_widgets(self, org, project_id=None, sprint_id=None):
        project, sprint = QComboBox(), QComboBox()
        self._fill_combo(project, org["projects"], "Unassigned", project_id)
        def refill():
            choices = [s for s in org["sprints"] if s["project_id"] == project.currentData()]
            self._fill_combo(sprint, choices, "Unassigned", sprint.currentData())
        project.currentIndexChanged.connect(refill)
        self._fill_combo(sprint, [s for s in org["sprints"] if s["project_id"]==project.currentData()],
                         "Unassigned", sprint_id)
        return project, sprint

    def _build_task_management_controls(self, layout):
        self._button_row(layout, (
            ("New Task", lambda: self._task_dialog()),
            ("New Subtask", lambda: self._task_dialog(child=True)),
            ("Edit Task Details", lambda: self._task_dialog(edit=True)),
            ("Assign Project / Sprint", self._assign_task_dialog),
        ))
        self._button_row(layout, (
            ("New Project", self._project_dialog), ("New Sprint", self._sprint_dialog),
            ("Add Progress Note", lambda: self._note_dialog("progress")),
            ("Record Next Step", lambda: self._note_dialog("plan")),
            ("Export All Tasks (CSV)", self._export_tasks),
        ))

    def _task_dialog(self, *, child=False, edit=False):
        try:
            path = self._path()
            selected = self._selected_action() if child or edit else {}
            source_locked=edit and selected["origin"]!="manual"
            if child and selected.get("parent_id"):
                raise ValueError("Only one subtask level is supported.")
            if child and selected.get("status") == "completed":
                raise ValueError("Reopen the parent before adding a subtask.")
            org = tasks.organization(path)
            description = QLineEdit(selected.get("description","") if edit else "")
            description.setReadOnly(source_locked)
            owner = QLineEdit((selected.get("owner") or "") if edit else "")
            due = QLineEdit((selected.get("due_date") or "") if edit else "")
            due.setPlaceholderText("YYYY-MM-DD or blank; existing source date may be retained")
            project, sprint = self._project_sprint_widgets(org, selected.get("project_id"), selected.get("sprint_id"))
            fields = [("Description",description),("Owner (optional)",owner),("Deadline (optional)",due)]
            if not edit:
                fields.extend([("Project",project),("Sprint",sprint)])
            title = ("Edit tracked owner and deadline (source wording preserved)" if source_locked else "Edit manual task") if edit else ("New subtask" if child else "New task")
            if not self._form(title,fields):
                return
            if source_locked:
                tasks.edit_task_owner_deadline(path,selected["id"],owner.text().strip() or None,due.text().strip() or None)
            elif edit:
                tasks.edit_task(path, selected["id"],description.text(),owner.text().strip() or None,due.text().strip() or None)
            else:
                tasks.create_task(path,description.text(),owner.text().strip() or None,due.text().strip() or None,
                                  parent_id=selected.get("id") if child else None,
                                  project_id=project.currentData(),sprint_id=sprint.currentData())
            self._refresh_actions()
        except Exception as error:
            QMessageBox.warning(self,"Task management",str(error))

    def _assign_task_dialog(self):
        try:
            action = self._selected_action()
            path = action["database_path"]
            project,sprint = self._project_sprint_widgets(tasks.organization(path),action["project_id"],action["sprint_id"])
            if self._form("Assign project and sprint",[("Project",project),("Sprint",sprint)]):
                tasks.assign_task(path,action["id"],project.currentData(),sprint.currentData())
                self._refresh_actions()
        except Exception as error:
            QMessageBox.warning(self,"Task assignment",str(error))

    def _project_dialog(self):
        try:
            name,description=QLineEdit(),QPlainTextEdit()
            description.setMaximumHeight(100)
            if self._form("Create project",[("Name",name),("Description",description)]):
                tasks.create_project(self._path(),name.text(),description.toPlainText())
                self._refresh_actions()
        except Exception as error:
            QMessageBox.warning(self,"Project",str(error))

    def _sprint_dialog(self):
        try:
            org=tasks.organization(self._path())
            if not org["projects"]:
                raise ValueError("Create a project first.")
            project=QComboBox()
            self._fill_combo(project,org["projects"],"Select project")
            name,start,end,goal=QLineEdit(),QLineEdit(str(reporting.utc_today())),QLineEdit(str(reporting.utc_today()+timedelta(days=4))),QPlainTextEdit()
            goal.setMaximumHeight(100)
            if self._form("Create sprint",[("Project",project),("Sprint name",name),("Start (YYYY-MM-DD)",start),
                                           ("End (YYYY-MM-DD)",end),("Sprint goal",goal)]):
                if not project.currentData():
                    raise ValueError("Choose a project.")
                tasks.create_sprint(self._path(),project.currentData(),name.text(),start.text().strip(),end.text().strip(),goal.toPlainText())
                self._refresh_actions()
        except Exception as error:
            QMessageBox.warning(self,"Sprint",str(error))

    def _note_dialog(self, kind):
        try:
            action=self._selected_action()
            note,ok=QInputDialog.getMultiLineText(self,"Record next step" if kind=="plan" else "Record progress",
                                                 "Record actual work or a planned next step:")
            if ok:
                tasks.add_progress(action["database_path"],action["id"],note,kind=kind)
                self.statusBar().showMessage("Note saved")
                self._show_task_notes()
        except Exception as error:
            QMessageBox.warning(self,"Task note",str(error))

    def _show_task_notes(self, *_):
        self.task_notes.clear()
        item = self.actions_list.currentItem()
        if item is None:
            return
        action = item.data(0, Qt.ItemDataRole.UserRole)
        if not action:
            return
        try:
            notes = tasks.progress_notes(action["database_path"], action["id"])
            self.task_notes.setPlainText("\n".join(
                f"{'Next step' if n['kind']=='plan' else 'Progress'} | {n['created_at']} UTC: {n['note']}"
                for n in notes) or "No progress notes or planned next steps.")
        except Exception as error:
            self.task_notes.setPlainText(str(error))

    def _refresh_task_tree(self):
        tree=self.actions_list
        expanded={tree.topLevelItem(i).data(0,Qt.ItemDataRole.UserRole)["id"]
                  for i in range(tree.topLevelItemCount()) if tree.topLevelItem(i).isExpanded()}
        current=tree.currentItem()
        selected=current.data(0,Qt.ItemDataRole.UserRole)["id"] if current else None
        tree.clear()
        path=self._path()
        if not Path(path).expanduser().is_file():
            return
        org=tasks.organization(path)
        projects={p["id"]:p["name"] for p in org["projects"]}
        sprints={s["id"]:s["name"] for s in org["sprints"]}
        self._fill_combo(self.action_project, org["projects"], "All projects", self.action_project.currentData())
        self._fill_combo(self.action_sprint, [s for s in org["sprints"] if not self.action_project.currentData() or s["project_id"]==self.action_project.currentData()], "All sprints", self.action_sprint.currentData())
        rows={a["id"]:a for a in list_action_items(path)}
        children={}
        for a in rows.values():
            children.setdefault(a["parent_id"],[]).append(a)
        def matches(action):
            return (not self.action_project.currentData() or action["project_id"]==self.action_project.currentData()) and (not self.action_sprint.currentData() or action["sprint_id"]==self.action_sprint.currentData()) and self.action_filter.currentText() in ("All", action["status"]) and all(
                field.text().strip().casefold() in str(action.get(name) or "").casefold()
                for name,field in self.action_fields.items())
        visible={a["id"] for a in rows.values() if matches(a)}
        context={a["parent_id"] for a in rows.values() if a["id"] in visible and a["parent_id"]}
        def make(a):
            a["database_path"]=str(Path(path).expanduser().resolve())
            related=children.get(a["id"],[])
            progress=f"{sum(c['status']=='completed' for c in related)}/{len(related)}" if related else ""
            origin="Manual" if a["origin"]=="manual" else ("Extracted" if a["meeting_id"] else "Extracted (source deleted)")
            item=QTreeWidgetItem([("Subtask: " if a["parent_id"] else "Parent: ")+a["description"],a["status"].replace("_"," ").title(),a["owner"] or "Unassigned",
                                  a["due_date"] or "",projects.get(a["project_id"],""),sprints.get(a["sprint_id"],""),origin,progress])
            item.setData(0,Qt.ItemDataRole.UserRole,a)
            item.setToolTip(0,a["description"])
            return item
        for a in children.get(None,[]):
            ident=a["id"]
            if ident not in visible and ident not in context:
                continue
            parent=make(a)
            tree.addTopLevelItem(parent)
            selected_item=parent if ident==selected else None
            for child in children.get(ident,[]):
                if child["id"] in visible:
                    item=make(child)
                    parent.addChild(item)
                    if child["id"]==selected:
                        selected_item=item
            parent.setExpanded(bool(children.get(ident)) or ident in expanded or (ident in context and ident not in visible) or
                               (selected_item is not None and selected_item is not parent))
            if selected_item is not None:
                tree.setCurrentItem(selected_item)

    def _export_text(self, content, format_, default_name):
        if format_=="clipboard":
            QApplication.clipboard().setText(content)
            self.statusBar().showMessage("Copied to clipboard")
            return
        suffix={"pdf":".pdf","csv":".csv"}.get(format_,".md")
        filename,_=QFileDialog.getSaveFileName(self,"Export document",default_name+suffix,
                                              {"pdf":"PDF (*.pdf)","csv":"CSV (*.csv)"}.get(format_,"Markdown (*.md)"))
        if not filename:
            return
        path=Path(filename)
        if path.suffix.lower()!=suffix:
            path=Path(str(path)+suffix)
            if path.exists() and QMessageBox.question(self,"Replace file?",str(path),
                    QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:
                return
        if path.resolve()==Path(self._path()).expanduser().resolve():
            raise ValueError("Cannot overwrite the database.")
        if format_=="pdf":
            write_pdf(path,content)
        else:
            path.write_text(content,encoding="utf-8")
        self.statusBar().showMessage("Exported "+str(path))

    def _export_tasks(self):
        try:
            filename,_=QFileDialog.getSaveFileName(self,"Export all tasks","tasks.csv","CSV (*.csv)")
            if filename:
                path=Path(filename)
                if path.suffix.lower()!=".csv":
                    path=Path(str(path)+".csv")
                    if path.exists() and QMessageBox.question(self,"Replace file?",str(path),
                            QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
                            QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:
                        return
                if path.resolve()==Path(self._path()).expanduser().resolve():
                    raise ValueError("Cannot overwrite the database.")
                path.write_text(reporting.tasks_csv(list_action_items(self._path())),encoding="utf-8")
                self.statusBar().showMessage("Exported "+str(path))
        except Exception as error:
            QMessageBox.warning(self,"CSV export",str(error))

    def _export_brief(self, format_):
        try:
            item=self.meetings_list.currentItem()
            if item is None:
                raise ValueError("Select an imported meeting.")
            brief=reporting.operational_brief(self._path(),item.data(Qt.ItemDataRole.UserRole))
            self._export_text(brief,format_,"operational-brief")
        except Exception as error:
            QMessageBox.warning(self,"Operational brief",str(error))

    def _delete_selected_meeting(self):
        try:
            if self._workers:
                raise ValueError("Wait until background operations finish before deleting a meeting.")
            item=self.meetings_list.currentItem()
            if item is None:
                raise ValueError("Select an imported meeting.")
            path=self._path()
            ident=item.data(Qt.ItemDataRole.UserRole)
            impact=tasks.deletion_impact(path,ident)
            message=("Permanently delete this meeting and its original transcript?\n\n"
                     + "\n".join(f"{key.replace('_',' ').title()}: {value}" for key,value in impact.items())
                     +"\n\nDecisions, meeting blockers, questions, source evidence, chunks and embeddings will be deleted. "
                     "All action items, subtasks, status histories and notes are preserved; extracted actions lose their source link. "
                     "This operation cannot be undone.")
            if QMessageBox.question(self,"Delete meeting",message,
                    QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No,
                    QMessageBox.StandardButton.No)!=QMessageBox.StandardButton.Yes:
                return
            tasks.delete_meeting(path,ident,confirmed=True)
            self.transcript_preview.clear()
            self.meeting_results.clear()
            self.preview_file_label.setText("Original transcript")
            self.history_sources.clear()
            self.history_results.clear()
            self._refresh_meetings()
            self._refresh_actions()
            self.meeting_status.setText("Meeting deleted; associated task records preserved.")
        except Exception as error:
            QMessageBox.warning(self,"Delete meeting",str(error))

    def _build_reports_page(self):
        page,layout=self._page("Reports","Deterministic reports based on recorded tasks, notes and status history (UTC dates).")
        form=QFormLayout()
        self.report_kind=QComboBox()
        self.report_kind.addItems(REPORT_KINDS)
        self.report_owner=QComboBox()
        self.report_owner.setEditable(True)
        self.report_owner.addItems(["Entire team","Michael"])
        self.report_project,self.report_sprint=QComboBox(),QComboBox()
        self.report_project.currentIndexChanged.connect(self._refresh_report_sprints)
        today=reporting.utc_today()
        self.report_start,self.report_end=QLineEdit(str(today)),QLineEdit(str(today))
        for label,widget in (("Report",self.report_kind),("Owner",self.report_owner),("Project",self.report_project),
                             ("Sprint",self.report_sprint),("Start date (custom)",self.report_start),
                             ("End / as-of date",self.report_end)):
            form.addRow(label,widget)
        layout.addLayout(form)
        self.generate_report_button=QPushButton("Generate Report")
        self.generate_report_button.clicked.connect(self._generate_report)
        layout.addWidget(self.generate_report_button)
        self.report_status=QLabel("No report generated.")
        self.report_status.setWordWrap(True)
        layout.addWidget(self.report_status)
        self.report_output=QPlainTextEdit()
        self.report_output.setReadOnly(True)
        layout.addWidget(self.report_output,1)
        self._button_row(layout,(("Copy Report",lambda: self._export_report("clipboard")),
                                 ("Export Markdown",lambda: self._export_report("markdown")),
                                 ("Export PDF",lambda: self._export_report("pdf")),
                                 ("Export CSV",lambda: self._export_report("csv"))))
        self.pages.addWidget(page)
        self._report_org={"projects":[],"sprints":[]}

    def _refresh_report_filters(self):
        try:
            if not Path(self._path()).expanduser().is_file():
                return
            self._report_org=tasks.organization(self._path())
            selected_project=self.report_project.currentData()
            self._fill_combo(self.report_project,self._report_org["projects"],"All projects",selected_project)
            self._refresh_report_sprints()
            owner=self.report_owner.currentText()
            people=sorted({"Michael"}|{a["owner"] for a in list_action_items(self._path()) if a["owner"]},key=str.casefold)
            self.report_owner.clear()
            self.report_owner.addItems(["Entire team",*people])
            self.report_owner.setCurrentText(owner or "Entire team")
        except Exception as error:
            self.report_status.setText("Unable to load report filters: "+str(error))

    def _refresh_report_sprints(self,*_):
        if not hasattr(self,"_report_org"):
            return
        project=self.report_project.currentData()
        selected=self.report_sprint.currentData()
        self._fill_combo(self.report_sprint,[s for s in self._report_org["sprints"] if not project or s["project_id"]==project],
                         "All sprints",selected)

    def _generate_report(self):
        try:
            kind=self.report_kind.currentText()
            end=date.fromisoformat(self.report_end.text().strip())
            owner=self.report_owner.currentText().strip()
            owner=None if not owner or owner=="Entire team" else owner
            project_id,sprint_id=self.report_project.currentData(),self.report_sprint.currentData()
            sprint=next((s for s in self._report_org["sprints"] if s["id"]==sprint_id),None)
            if kind=="Daily standup":
                start=end
            elif kind=="Weekly status":
                start=end-timedelta(days=end.weekday())
            elif kind.startswith("Sprint"):
                if not sprint:
                    raise ValueError("Choose a sprint for a sprint report.")
                sprint_start,sprint_end=date.fromisoformat(sprint["start_date"]),date.fromisoformat(sprint["end_date"])
                if kind=="Sprint review":
                    start,end=sprint_start,sprint_end
                else:
                    if not sprint_start<=end<=sprint_end:
                        raise ValueError("Choose an as-of date within the sprint.")
                    start=end if kind=="Sprint standup" else sprint_start
            else:
                start=date.fromisoformat(self.report_start.text().strip())
            path=self._path()
            self.report_output.clear()
            self._report_csv = ""
            def operation():
                result=reporting.report(path,str(start),str(end),owner=owner,project_id=project_id,sprint_id=sprint_id)
                rows = [{**t, "status": t["status_as_of"], "project_id": t["project_as_of"], "sprint_id": t["sprint_as_of"]} for t in result["tasks"]]
                return reporting.markdown(result,kind), reporting.tasks_csv(rows)
            def show(result):
                content, self._report_csv = result
                self.report_output.setPlainText(content)
                self.report_status.setText("Report generated from recorded data. Exports use this snapshot.")
            self._run_operation(operation,self.generate_report_button,self.report_status,show)
        except Exception as error:
            QMessageBox.warning(self,"Report",str(error))

    def _export_report(self, format_):
        try:
            content=self.report_output.toPlainText()
            if not content:
                raise ValueError("Generate a report first.")
            self._export_text(self._report_csv if format_=="csv" else content,format_,"status-report")
        except Exception as error:
            QMessageBox.warning(self,"Report export",str(error))

    def _build_dashboard_page(self):
        page,layout=self._page("Dashboard","Current recorded task and sprint progress; parent tasks and subtasks are counted separately.")
        button=QPushButton("Refresh Dashboard")
        button.clicked.connect(self._refresh_dashboard)
        layout.addWidget(button)
        self.dashboard_output=QPlainTextEdit()
        self.dashboard_output.setReadOnly(True)
        layout.addWidget(self.dashboard_output,1)
        self.pages.addWidget(page)

    def _refresh_dashboard(self):
        try:
            result=reporting.dashboard(self._path())
            lines=["Current task counts (UTC)"]
            for name,count in result["counts"].items():
                lines.append(f"{name.replace('_',' ').title()}: {count}")
            lines.extend(["","Subtasks"])
            lines.extend(f"{name.replace('_',' ').title()}: {count}" for name,count in result["subtask_counts"].items())
            lines.extend(["",f"Overdue: {result['overdue']}",f"Unassigned owner: {result['unassigned_owner']}",
                          f"Unassigned project: {result['unassigned_project']}",f"Unassigned sprint: {result['unassigned_sprint']}",
                          f"Parent-task completion: {result['completion_percent']:.1f}%","","Sprint progress"])
            for sprint in result["sprint_progress"]:
                percent=100*sprint["completed"]/sprint["total"] if sprint["total"] else 0
                lines.append(f"{sprint['project']} / {sprint['name']}: {sprint['completed']}/{sprint['total']} tasks ({percent:.1f}%), "
                             f"{sprint['subtasks_completed']}/{sprint['subtasks_total']} subtasks")
            self.dashboard_output.setPlainText("\n".join(lines))
        except Exception as error:
            self.dashboard_output.setPlainText("Unable to load dashboard: "+str(error))
