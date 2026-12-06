"""Local task management on the version 3 schema."""
from datetime import date
from uuid import uuid4
from meeting_to_action.storage import _connection

def _date(value):
    return date.fromisoformat(value).isoformat() if value else None

def create_project(path, name, description=""):
    if not name.strip():
        raise ValueError("Project name required")
    ident = str(uuid4())
    with _connection(path) as conn:
        conn.execute("INSERT INTO projects VALUES (?,?,?)", (ident,name.strip(),description))
    return ident

def create_sprint(path, project_id, name, start_date, end_date, goal=""):
    start, end = _date(start_date), _date(end_date)
    if not name.strip() or not start or not end or start > end:
        raise ValueError("Valid sprint name and dates required")
    ident = str(uuid4())
    with _connection(path) as conn:
        conn.execute("INSERT INTO sprints(id,project_id,name,start_date,end_date,goal) VALUES (?,?,?,?,?,?)",
                     (ident,project_id,name.strip(),start,end,goal))
    return ident

def create_task(path, description, owner=None, due_date=None, *, parent_id=None, project_id=None, sprint_id=None):
    if not description.strip():
        raise ValueError("Task description required")
    ident = str(uuid4())
    with _connection(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        if parent_id:
            parent = conn.execute("SELECT parent_id,status FROM action_items WHERE id=?", (parent_id,)).fetchone()
            if not parent or parent[0] or parent[1]=='completed':
                raise ValueError("Select an incomplete top-level parent")
        conn.execute("""INSERT INTO action_items(id,description,owner,due_date,origin,parent_id,project_id,sprint_id)
                     VALUES (?,?,?,?,'manual',?,?,?)""",
                     (ident,description.strip(),owner or None,_date(due_date),parent_id,project_id,sprint_id))
    return ident

def edit_task(path, task_id, description, owner=None, due_date=None):
    if not description.strip():
        raise ValueError("Task description required")
    with _connection(path) as conn:
        cursor = conn.execute("""UPDATE action_items SET description=?,owner=?,due_date=?,updated_at=CURRENT_TIMESTAMP
                              WHERE id=? AND origin='manual'""",
                              (description.strip(),owner or None,_date(due_date),task_id))
        if cursor.rowcount != 1:
            raise ValueError("Only manual tasks can be edited")

def assign_task(path, task_id, project_id=None, sprint_id=None):
    with _connection(path) as conn:
        cursor = conn.execute("UPDATE action_items SET project_id=?,sprint_id=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                              (project_id,sprint_id,task_id))
        if cursor.rowcount != 1:
            raise KeyError(task_id)

def add_progress(path, task_id, note):
    if not note.strip():
        raise ValueError("Progress note required")
    with _connection(path) as conn:
        conn.execute("INSERT INTO action_progress_notes(id,action_id,note) VALUES (?,?,?)",
                     (str(uuid4()),task_id,note.strip()))

def progress_notes(path, task_id):
    with _connection(path) as conn:
        conn.row_factory = __import__('sqlite3').Row
        return [dict(r) for r in conn.execute("SELECT * FROM action_progress_notes WHERE action_id=? ORDER BY created_at,rowid",(task_id,))]

def organization(path):
    with _connection(path) as conn:
        conn.row_factory = __import__('sqlite3').Row
        return {table: [dict(r) for r in conn.execute("SELECT * FROM "+table+" ORDER BY name")]
                for table in ("projects","sprints")}

def child_progress(path, task_id):
    with _connection(path) as conn:
        total, complete = conn.execute("SELECT COUNT(*),COALESCE(SUM(status='completed'),0) FROM action_items WHERE parent_id=?", (task_id,)).fetchone()
        return complete,total

def deletion_impact(path, meeting_id):
    with _connection(path) as conn:
        if not conn.execute("SELECT 1 FROM meetings WHERE id=?", (meeting_id,)).fetchone():
            raise KeyError(meeting_id)
        counts = {t: conn.execute("SELECT COUNT(*) FROM "+t+" WHERE meeting_id=?", (meeting_id,)).fetchone()[0]
                  for t in ("decisions","action_items","blockers","open_questions","evidence_spans","transcript_chunks")}
        counts["chunk_embeddings"] = conn.execute("SELECT COUNT(*) FROM chunk_embeddings WHERE chunk_id IN (SELECT id FROM transcript_chunks WHERE meeting_id=?)",(meeting_id,)).fetchone()[0]
        counts["status_history_preserved"] = conn.execute("SELECT COUNT(*) FROM action_status_events WHERE action_id IN (SELECT id FROM action_items WHERE meeting_id=?)",(meeting_id,)).fetchone()[0]
        counts["subtasks_preserved"] = conn.execute("SELECT COUNT(*) FROM action_items WHERE parent_id IN (SELECT id FROM action_items WHERE meeting_id=?)",(meeting_id,)).fetchone()[0]
        return counts

def delete_meeting(path, meeting_id, *, confirmed=False):
    if not confirmed:
        raise ValueError("Explicit confirmation required")
    with _connection(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        # Preserve all tasks, histories and hierarchy; source evidence is removed.
        if conn.execute("DELETE FROM meetings WHERE id=?", (meeting_id,)).rowcount != 1:
            raise KeyError(meeting_id)
