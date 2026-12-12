"""Replay authored lifecycle events via production APIs; compare reporting outputs."""
import argparse
import json
import sqlite3
import tempfile
from pathlib import Path

from meeting_to_action import tasks, reporting
from meeting_to_action.storage import initialize_database, change_action_status
from run_week8_evaluation import checked, read, write


def replay(db, manifest, ledger):
    project = tasks.create_project(db, "Atlas")
    weeks = {}
    for m in manifest["meetings"]:
        weeks.setdefault(m["sprint"], []).append(m["date"])
    sprints = {number: tasks.create_sprint(db, project, f"Sprint {number}",
               min(days), max(days)) for number, days in weeks.items()}
    meeting_sprint = {m["id"]: m["sprint"] for m in manifest["meetings"]}
    ids, current = {}, {}
    for event in ledger["events"]:
        kind, tid, stamp = event["kind"], event.get("task_id"), event["timestamp"]
        if not tid:
            continue
        if kind == "new":
            sprint = event.get("sprint") or meeting_sprint[event["meeting_id"]]
            action = tasks.create_task(db, event["description"], event["owner"],
                event["due_date"], parent_id=ids.get(event.get("parent_id")),
                project_id=project, sprint_id=sprints[sprint])
            ids[tid] = action
            current[tid] = {"owner":event["owner"], "due":event["due_date"]}
            with sqlite3.connect(db) as conn:
                conn.execute("UPDATE action_items SET created_at=?,updated_at=? WHERE id=?", (stamp,stamp,action))
                conn.execute("UPDATE action_assignment_events SET changed_at=? WHERE action_id=?", (stamp,action))
            continue
        action = ids[tid]
        state = current[tid]
        def retime(table, column="changed_at"):
            # Latest inserted row only; earlier history remains intact.
            with sqlite3.connect(db) as conn:
                conn.execute(f"UPDATE {table} SET {column}=? WHERE rowid=(SELECT rowid FROM {table} WHERE action_id=? ORDER BY rowid DESC LIMIT 1)", (stamp,action))
        if kind in ("status","block","resolve"):
            status = event["status"] if kind=="status" else ("blocked" if kind=="block" else "in_progress")
            if change_action_status(db,action,status,event["text"]):
                retime("action_status_events")
                with sqlite3.connect(db) as conn:
                    conn.execute("UPDATE action_items SET completed_at=?,updated_at=? WHERE id=?", (stamp if status=="completed" else None,stamp,action))
        elif kind in ("transfer","defer"):
            sprint = sprints[event["sprint"]] if kind=="transfer" else None
            if tasks.assign_task(db,action,project,sprint):
                retime("action_assignment_events")
            if kind=="defer":
                state["due"]=None
                if tasks.edit_task_owner_deadline(db,action,state["owner"],None):
                    retime("action_details_events")
        elif kind in ("reassign","deadline_change"):
            if kind=="reassign":
                state["owner"]=event["owner"]
            else:
                state["due"]=event["due_date"]
            if tasks.edit_task_owner_deadline(db,action,state["owner"],state["due"]):
                retime("action_details_events")
        elif kind in ("progress","plan"):
            tasks.add_progress(db,action,event["text"],kind=kind)
            retime("action_progress_notes","created_at")
    return ids,sprints


def compare(db,ids,sprints,expected,start,end,label):
    result=reporting.report(db,start,end,sprint_id=sprints[expected["sprint"]] if expected["sprint"] else None)
    inverse={v:k for k,v in ids.items()}
    rows=result["tasks"]
    actual={"task_statuses":{inverse[t["id"]]:t["status_as_of"] for t in rows},
            "counts":result["counts"],"subtask_counts":result["subtask_counts"],
            "completion_percent":result["completion_percent"],
            "overdue_ids":sorted(inverse[t["id"]] for t in rows if t["overdue"]),
            "owners":{inverse[t["id"]]:t["owner"] for t in rows}}
    reference={k:expected[k] for k in actual}
    reference["overdue_ids"]=sorted(reference["overdue_ids"])
    mismatch={k:{"expected":reference[k],"actual":actual[k]} for k in actual if actual[k]!=reference[k]}
    return {"case":label,"passed":not mismatch,"mismatches":mismatch,"actual":actual}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("dataset",type=Path)
    p.add_argument("output",type=Path)
    args=p.parse_args()
    manifest,hashes=checked(args.dataset,"heldout_draft")
    args.output.mkdir(parents=True,exist_ok=False)
    ledger=read(args.dataset/"master_task_ledger.json")
    results=[]
    with tempfile.TemporaryDirectory() as directory:
        db=initialize_database(Path(directory)/"reports.sqlite")
        ids,sprints=replay(db,manifest,ledger)
        for expected in read(args.dataset/"expected_daily_reports.json"):
            day=expected["date"]
            results.append(compare(db,ids,sprints,expected,day,day,"daily "+day))
        for week in read(args.dataset/"expected_weekly_and_sprint_reports.json"):
            for scope in ("team","sprint"):
                results.append(compare(db,ids,sprints,week[scope],week["start"],week["end"],f"week {week['week']} {scope}"))
        # Replay through each morning's meeting cutoff rather than including
        # Friday afternoon planning in the same calendar-day report.
        for expected in read(args.dataset/"expected_standup_snapshots.json"):
            mid=expected["meeting_id"]
            cutoff=next(i for i,m in enumerate(manifest["meetings"]) if m["id"]==mid)
            prefix={m["id"] for m in manifest["meetings"][:cutoff+1]}
            partial=Path(directory)/(mid+".sqlite")
            initialize_database(partial)
            local_ids,local_sprints=replay(partial,manifest,{"events":[e for e in ledger["events"] if e["meeting_id"] in prefix]})
            day=expected["date"]
            results.append(compare(partial,local_ids,local_sprints,expected,day,day,"standup "+mid))
    summary={"cases":len(results),"passed":sum(r["passed"] for r in results),"failed":sum(not r["passed"] for r in results),
             "scope":"Production task APIs and report() on synthetic authored lifecycle events, not LLM-extracted lifecycle events.",
             "limitations":"Deferred disposition is not a production status field; standalone deferred-id comparison excluded. No UI/PDF timing or full end-to-end extraction claim.",
             "dataset_hashes":hashes}
    write(args.output/"report_cases.json",results)
    write(args.output/"report_metrics.json",summary)
    print(json.dumps(summary,indent=2))
    if summary["failed"]:
        raise SystemExit(1)

if __name__=="__main__":
    main()
