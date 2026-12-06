"""Deterministic local reporting; all dates are UTC calendar dates."""
import csv
import io
from datetime import date
from collections import Counter
from meeting_to_action.storage import _connection

def report(path, start, end, *, owner=None, project_id=None, sprint_id=None):
    start, end = date.fromisoformat(start), date.fromisoformat(end)
    if start > end:
        raise ValueError("Start must not follow end")
    with _connection(path) as conn:
        conn.row_factory = __import__('sqlite3').Row
        tasks = [dict(x) for x in conn.execute("SELECT * FROM action_items ORDER BY created_at,id")]
        events = [dict(x) for x in conn.execute("SELECT * FROM action_status_events ORDER BY changed_at,rowid")]
        notes = [dict(x) for x in conn.execute("SELECT * FROM action_progress_notes ORDER BY created_at,rowid")]
        sprint = conn.execute("SELECT * FROM sprints WHERE id=?",(sprint_id,)).fetchone() if sprint_id else None
    rows = [t for t in tasks if t["created_at"][:10] <= end.isoformat() and
            (not owner or (t["owner"] or "").casefold()==owner.casefold()) and
            (not project_id or t["project_id"]==project_id) and
            (not sprint_id or t["sprint_id"]==sprint_id)]
    def in_range(value):
        return start.isoformat() <= value[:10] <= end.isoformat()
    for t in rows:
        changes = [e for e in events if e["action_id"]==t["id"]]
        earlier = [e for e in changes if e["changed_at"][:10]<=end.isoformat()]
        t["status_as_of"] = earlier[-1]["new_status"] if earlier else (changes[0]["old_status"] if changes else t["status"])
        t["completed_in_period"] = any(e["new_status"]=="completed" and in_range(e["changed_at"]) for e in changes)
        t["notes_in_period"] = [n["note"] for n in notes if n["action_id"]==t["id"] and in_range(n["created_at"])]
        t["events_in_period"] = [e for e in changes if in_range(e["changed_at"])]
        try:
            due = date.fromisoformat(t["due_date"] or "")
        except ValueError:
            due = None
        t["overdue"] = bool(due and due<end and t["status_as_of"]!="completed")
    # Count top-level commitments separately from subtasks.
    totals = dict(Counter(t["status_as_of"] for t in rows if not t["parent_id"]))
    subtotals = dict(Counter(t["status_as_of"] for t in rows if t["parent_id"]))
    count = sum(totals.values())
    return {"start":str(start),"end":str(end),"tasks":rows,"counts":totals,"subtask_counts":subtotals,
            "completion_percent":100*totals.get("completed",0)/count if count else 0,
            "sprint":dict(sprint) if sprint else None,
            "scope_note":"Status reconstructed from audit events; owner/project/sprint fields reflect current assignments."}

def markdown(result):
    lines = [f"# Status report: {result['start']} to {result['end']}", "",result["scope_note"],"",
             f"Parent tasks: {result['counts']}",f"Subtasks: {result['subtask_counts']}",
             f"Parent completion: {result['completion_percent']:.1f}%",""]
    if result["sprint"]:
        lines.extend(["Sprint goal: "+result["sprint"]["goal"],""])
    for t in result["tasks"]:
        lines.append(f"- [{t['status_as_of']}] {t['description']} | {t['owner'] or 'Unassigned'} | {t['due_date'] or 'No deadline'}"+(" | OVERDUE" if t["overdue"] else ""))
        if t["completed_in_period"]: lines.append("  - Completion recorded during period")
        lines.extend("  - Progress: "+n for n in t["notes_in_period"])
        lines.extend(f"  - {e['changed_at']}: {e['old_status']} -> {e['new_status']} | {e['note'] or ''}" for e in t["events_in_period"])
    return "\n".join(lines)

def tasks_csv(rows):
    out=io.StringIO()
    fields=["id","parent_id","description","owner","due_date","status","origin","project_id","sprint_id","completed_at"]
    writer=csv.DictWriter(out,fieldnames=fields,extrasaction="ignore")
    writer.writeheader()
    # Prevent spreadsheet formula execution for user-provided strings.
    for row in rows:
        writer.writerow({k: ("'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v) for k,v in row.items()})
    return out.getvalue()
