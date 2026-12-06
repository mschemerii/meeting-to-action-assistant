"""Deterministic reporting and exports from local records, never model guesses."""
from collections import Counter, defaultdict
import csv
from datetime import date, datetime, timedelta, timezone
import io
import re
import sqlite3

from meeting_to_action.storage import _connection

STATUSES = ("open", "in_progress", "blocked", "completed")

def utc_today():
    return datetime.now(timezone.utc).date()

def resolve_due_date(value, meeting_date=None):
    """Resolve only an ISO date or an unambiguous relative deadline.

    Ambiguous 'next week', 'soon', and unlabeled meeting dates stay unresolved.
    """
    if not value:
        return None
    value = value.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        try:
            return date.fromisoformat(value)
        except ValueError:
            return None
    if not meeting_date:
        return None
    try:
        base = date.fromisoformat(meeting_date)
    except ValueError:
        return None
    value = value.casefold()
    if value == "today":
        return base
    if value == "tomorrow":
        return base + timedelta(days=1)
    match = re.fullmatch(r"in (\d{1,3}) days?", value)
    if match:
        return base + timedelta(days=int(match.group(1)))
    # Bare weekdays are ambiguous when the speaker is referring to a different
    # week. Only 'this <weekday>' (same ISO week) is explicitly resolved.
    days = ("monday","tuesday","wednesday","thursday","friday","saturday","sunday")
    if value.startswith("this ") and value[5:] in days:
        delta = days.index(value[5:])-base.weekday()
        return base+timedelta(days=delta) if delta>=0 else None
    if value.startswith("next ") and value[5:] in days:
        return base+timedelta(days=7-base.weekday()+days.index(value[5:]))
    return None

def _status_at(task, events, cutoff):
    before = [e for e in events if e["changed_at"] <= cutoff]
    if before:
        return before[-1]["new_status"]
    if events:
        return events[0]["old_status"] or "open"
    if task["status"] == "completed" and task["completed_at"] and task["completed_at"] > cutoff:
        return "open"
    return task["status"]

def _assignment_at(task, events, cutoff):
    before = [e for e in events if e["changed_at"] <= cutoff]
    if before:
        return before[-1]["new_project_id"], before[-1]["new_sprint_id"]
    if events:
        return events[0]["old_project_id"], events[0]["old_sprint_id"]
    return task["project_id"],task["sprint_id"]

def _details_at(task, events, cutoff):
    before=[event for event in events if event["changed_at"]<=cutoff]
    if before:
        event=before[-1]
        return event["new_description"],event["new_owner"],event["new_due_date"]
    if events:
        event=events[0]
        return event["old_description"],event["old_owner"],event["old_due_date"]
    return task["description"],task["owner"],task["due_date"]

def report(path, start, end, *, owner=None, project_id=None, sprint_id=None):
    start, end = date.fromisoformat(start), date.fromisoformat(end)
    if start > end:
        raise ValueError("Start must not follow end")
    first,last = start.isoformat(),end.isoformat()
    cutoff = last+" 23:59:59.999999"
    with _connection(path) as conn:
        conn.row_factory = sqlite3.Row
        # One read transaction gives a consistent view across all report tables.
        conn.execute("BEGIN")
        tasks = [dict(x) for x in conn.execute("""SELECT a.*,m.meeting_date FROM action_items a
                   LEFT JOIN meetings m ON a.meeting_id=m.id ORDER BY a.created_at,a.id""")]
        events, notes, assignments, details = defaultdict(list),defaultdict(list),defaultdict(list),defaultdict(list)
        for table,field,target in (("action_status_events","changed_at",events),
                    ("action_progress_notes","created_at",notes),("action_assignment_events","changed_at",assignments),
                    ("action_details_events","changed_at",details)):
            for row in conn.execute(f"SELECT * FROM {table} ORDER BY {field},rowid"):
                target[row["action_id"]].append(dict(row))
        projects = {row["id"]:dict(row) for row in conn.execute("SELECT * FROM projects")}
        sprints = {row["id"]:dict(row) for row in conn.execute("SELECT * FROM sprints")}
        # Meeting-level blockers have no owner or sprint relationship; do not
        # fabricate a connection. Show them separately only for a team report.
        meeting_blockers = [dict(row) for row in conn.execute("""SELECT b.*,m.title,m.meeting_date
                  FROM blockers b JOIN meetings m ON m.id=b.meeting_id
                  WHERE COALESCE(m.meeting_date,substr(b.created_at,1,10)) BETWEEN ? AND ?
                  ORDER BY b.created_at,b.id""",(first,last))] if not (owner or project_id or sprint_id) else []
    if project_id and project_id not in projects:
        raise KeyError("Unknown project")
    if sprint_id and (sprint_id not in sprints or (project_id and sprints[sprint_id]["project_id"]!=project_id)):
        raise ValueError("Sprint does not belong to the selected project")
    def in_range(value):
        return first <= value[:10] <= last
    rows = []
    for task in tasks:
        if task["created_at"] > cutoff:
            continue
        ident = task["id"]
        project,sprint = _assignment_at(task,assignments[ident],cutoff)
        description,assigned_owner,due_date=_details_at(task,details[ident],cutoff)
        if owner and (assigned_owner or "").casefold()!=owner.casefold():
            continue
        if project_id and project!=project_id or sprint_id and sprint!=sprint_id:
            continue
        status = _status_at(task,events[ident],cutoff)
        due = resolve_due_date(due_date,task["meeting_date"])
        current_notes = [n for n in notes[ident] if in_range(n["created_at"])]
        changes = [e for e in events[ident] if in_range(e["changed_at"])]
        transfers = [e for e in assignments[ident] if e["changed_at"]<=cutoff and
                     e["new_sprint_id"]==sprint and e["old_sprint_id"] and
                     e["old_sprint_id"]!=sprint and _status_at(task,events[ident],e["changed_at"])!="completed"]
        row = {**task,"description":description,"owner":assigned_owner,"due_date":due_date,"status_as_of":status,"project_as_of":project,"sprint_as_of":sprint,
               "project_name":projects.get(project,{}).get("name"),
               "sprint_name":sprints.get(sprint,{}).get("name"),
               "resolved_due_date":str(due) if due else None,
               "overdue":bool(due and due<end and status!="completed"),
               "upcoming":bool(due and end<=due<=end+timedelta(days=7) and status!="completed"),
               "completed_in_period":any(e["new_status"]=="completed" for e in changes) or
                    bool(not events[ident] and task["completed_at"] and in_range(task["completed_at"])),
               "notes_in_period":[n["note"] for n in current_notes if n["kind"]=="progress"],
               "plans_in_period":[n["note"] for n in current_notes if n["kind"]=="plan"],
               "events_in_period":changes,
               "carried_from":sprints.get(transfers[-1]["old_sprint_id"],{}).get("name") if transfers else None}
        rows.append(row)
    # Separate parents and subtasks to avoid double counting work.
    def counts(subtasks):
        counter=Counter(t["status_as_of"] for t in rows if bool(t["parent_id"])==subtasks)
        return {status:counter[status] for status in STATUSES}
    totals,subtotals=counts(False),counts(True)
    count=sum(totals.values())
    sprint_progress=[]
    for ident,sprint_record in sprints.items():
        if project_id and sprint_record["project_id"]!=project_id or sprint_id and ident!=sprint_id:
            continue
        members=[t for t in rows if t["sprint_as_of"]==ident]
        parents=[t for t in members if not t["parent_id"]]
        children=[t for t in members if t["parent_id"]]
        sprint_progress.append({"name":sprint_record["name"],"project":projects[sprint_record["project_id"]]["name"],
                                "completed":sum(t["status_as_of"]=="completed" for t in parents),
                                "total":len(parents),"subtasks_completed":sum(t["status_as_of"]=="completed" for t in children),
                                "subtasks_total":len(children)})
    return {"start":first,"end":last,"tasks":rows,"counts":totals,"subtask_counts":subtotals,"sprint_progress":sprint_progress,
            "completion_percent":100*totals["completed"]/count if count else 0,
            "sprint":sprints.get(sprint_id),"project":projects.get(project_id),"owner":owner,
            "meeting_blockers":meeting_blockers,
            "unassigned_owner":sum(not t["owner"] for t in rows),
            "unassigned_project":sum(not t["project_as_of"] for t in rows),
            "unassigned_sprint":sum(not t["sprint_as_of"] for t in rows),
            "scope_note":"UTC calendar dates; status, recorded field edits and sprint/project transfers reconstructed as of period end. Sprint completion uses membership as of period end; parent tasks and subtasks are separate. Pre-audit edits and blockers without history cannot be reconstructed."}

def markdown(result, title="Status report"):
    def label(t):
        prefix="Subtask" if t["parent_id"] else "Task"
        return f"{prefix}: {t['description']} | {t['owner'] or 'Unassigned'} | {t['status_as_of']} | due {t['due_date'] or 'unspecified'}"
    lines=[f"# {title}",f"{result['start']} through {result['end']} (UTC)","",
           f"Owner: {result['owner'] or 'Entire team'}",
           "Project: "+(result["project"]["name"] if result["project"] else "All"),
           "Sprint: "+(result["sprint"]["name"] if result["sprint"] else "All"),"",
           result["scope_note"],"",f"Parent tasks: {result['counts']}",
           f"Subtasks: {result['subtask_counts']}",
           f"Parent completion: {result['completion_percent']:.1f}%",
           f"Unassigned owner/project/sprint: {result['unassigned_owner']}/{result['unassigned_project']}/{result['unassigned_sprint']}",""]
    if result["sprint"]:
        lines.extend(["Sprint goal: "+result["sprint"]["goal"],""])
    rows=result["tasks"]
    def section(heading,selected,render=label):
        lines.extend(["## "+heading])
        lines.extend(["- "+render(t) for t in selected] or ["- None recorded"])
        lines.append("")
    section("Completed during period",[t for t in rows if t["completed_in_period"]])
    section("In progress at period end",[t for t in rows if t["status_as_of"]=="in_progress"])
    section("Open commitments",[t for t in rows if t["status_as_of"]=="open"])
    section("Blocked tasks",[t for t in rows if t["status_as_of"]=="blocked"])
    section("Overdue commitments",[t for t in rows if t["overdue"]])
    section("Upcoming deadlines (next 7 days)",[t for t in rows if t["upcoming"]])
    section("Carried over from earlier sprints",[t for t in rows if t["carried_from"]],lambda t:label(t)+" | from "+t["carried_from"])
    section("Meeting-level blockers recorded in period (current resolution state)",result["meeting_blockers"],
            lambda b:f"{b['description']} | {b['status']} | {b['title']}")
    lines.append("## Recorded work and status changes")
    any_work=False
    for t in rows:
        for note in t["notes_in_period"]:
            any_work=True
            lines.append(f"- {t['description']}: {note}")
        for e in t["events_in_period"]:
            any_work=True
            lines.append(f"- {t['description']}: {e['changed_at']} {e['old_status']} -> {e['new_status']} | {e['note'] or ''}")
    if not any_work: lines.append("- None recorded")
    lines.extend(["","## Planned next steps"])
    plans=[f"- {t['description']}: {note}" for t in rows for note in t["plans_in_period"]]
    lines.extend(plans or ["- None explicitly recorded"])
    return "\n".join(lines)+"\n"

def dashboard(path, *, as_of=None):
    day=str(as_of or utc_today())
    result=report(path,day,day)
    return {"counts":result["counts"],"subtask_counts":result["subtask_counts"],
            "overdue":sum(t["overdue"] for t in result["tasks"]),
            "unassigned_owner":result["unassigned_owner"],"unassigned_project":result["unassigned_project"],
            "unassigned_sprint":result["unassigned_sprint"],"completion_percent":result["completion_percent"],
            "sprint_progress":result["sprint_progress"]}

def tasks_csv(rows):
    out=io.StringIO(newline="")
    fields=["id","parent_id","description","owner","due_date","status","origin","project_id","sprint_id","completed_at"]
    writer=csv.DictWriter(out,fieldnames=fields,extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({k: ("'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@","\t","\r")) else v) for k,v in row.items()})
    return out.getvalue()

def operational_brief(path, meeting_id):
    """Export only persisted records and their source evidence."""
    from meeting_to_action.storage import get_meeting, get_extraction, list_action_items
    meeting=get_meeting(path,meeting_id)
    data=get_extraction(path,meeting_id)
    tracked={t["id"]:t for t in list_action_items(path) if t["meeting_id"]==meeting_id}
    lines=["# Operational brief",meeting["title"],f"Meeting date: {meeting['meeting_date'] or 'Not recorded'}",
           f"Processing status: {meeting['processing_status'] or 'imported'}",""]
    if meeting.get("processing_notes"):
        lines.extend(["Processing notes: "+meeting["processing_notes"],""])
    for category in ("decisions","action_items","blockers","unresolved_questions"):
        lines.append("## "+category.replace("_"," ").title())
        for item in data[category]:
            title=item.get("statement") or item.get("description") or item.get("question")
            detail=""
            if category=="action_items":
                detail=f" | Source owner: {item['owner'] or 'Unassigned'} | Source due: {item['due_date'] or 'Unspecified'} | Status: {item['status']}"
                current=tracked.get(item["id"])
                if current and (current["owner"],current["due_date"])!=(item["owner"],item["due_date"]):
                    detail+=f" | Tracked owner: {current['owner'] or 'Unassigned'} | Tracked due: {current['due_date'] or 'Unspecified'}"
            lines.append("- "+title+detail)
            lines.append("  Evidence: "+(item.get("quotation") or "Unavailable"))
            if item.get("start_char") is not None:
                lines.append(f"  Source characters {item['start_char']}–{item['end_char']}")
        if not data[category]:
            lines.append("- None recorded")
        lines.append("")
    return "\n".join(lines)+"\n"
