#!/usr/bin/env python3
"""Build a reproducible, scripted synthetic longitudinal benchmark (not real meetings).

All positive labels originate in authored event lines; surrounding discussion is
conditional or explanatory. Human review is mandatory before held-out use.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import random
import re
from collections import Counter
from copy import deepcopy
from datetime import date, datetime, time, timedelta
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

DATASET_ID = 'W8-SYN-ATLAS-01'
TEAM = {
    'Michael': 'AI and Automation Engineer', 'Sarah': 'Product Owner',
    'David': 'Technical Lead', 'Emily': 'Software Engineer',
    'James': 'Data Engineer', 'Rachel': 'QA and Test Engineer',
}
NAMES = list(TEAM)
FIRST = date(2026, 9, 14)
PROJECT = 'Atlas Workflow Reliability (fictional)'
DAYS = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday']
GOALS = [
    'Reliable local workflow execution and auditable retry behavior',
    'Integrate the workflow adapter and validate event delivery end to end',
    'Grounded evidence retrieval, task lifecycle visibility and reporting',
    'Release readiness, performance measurement and recovery validation',
]
# Topic cards: artifact | failure mode | observable evidence | constraint | alternative | test case.
CARDS = [
    [
        ('retry coordinator', 'a worker loses its acknowledgement after writing a result', 'the execution identifier appears twice but the durable completion row appears once', 'a retry must not duplicate a durable side effect', 'a bounded retry queue with an explicit terminal state', 'interrupt a worker between commit and acknowledgement'),
        ('acceptance checklist', 'an exception looks like a successful run in a summary', 'the displayed success count disagrees with the stored terminal state', 'an operator must distinguish failure from pending work', 'separate outcome and processing indicators', 'compare the checklist with a deliberately failed sample'),
        ('event contract', 'a producer sends a status before the consumer has a matching execution record', 'the correlation key is present but the status transition is rejected', 'the consumer must not invent a missing execution', 'validate identifiers and park unmatched records', 'deliver an event before its corresponding start record'),
        ('workflow adapter', 'a client repeats a request after a connection closes', 'both request logs carry the same stable identifier', 'idempotency has to survive a client restart', 'use the existing request identifier rather than a timestamp', 'repeat the same request after closing the connection'),
        ('seed fixture set', 'a sample field uses an old spelling for a required timestamp', 'schema validation fails before the worker sees a record', 'fixtures must not contain any real customer information', 'generate schema-versioned synthetic event rows', 'load one valid sample and one deliberately malformed sample'),
        ('failure-path test matrix', 'a happy-path test passes while a delayed acknowledgement remains untested', 'the test list has no case for a retry after durable commit', 'tests should assert persistent state instead of only a return code', 'use a controlled fake acknowledgement transport', 'force an acknowledgement timeout after a successful transaction'),
    ],
    [
        ('retry telemetry and terminal states', 'the backoff timer and the persisted state disagree after a restart', 'the next-attempt field is earlier than the restored queue clock', 'a restart must not create extra attempts', 'recalculate delay from a durable scheduled time', 'restart while two retries are waiting'),
        ('integration acceptance criteria', 'a delivery is shown as complete before the downstream record is available', 'the dashboard total includes a pending acknowledgement', 'a visible completion claim needs durable evidence', 'keep a pending acknowledgement state separate', 'observe a delayed downstream acknowledgement'),
        ('canonical event schema', 'a producer serializes the correlation identifier under two field names', 'the validator reports a missing canonical key', 'an adapter cannot silently guess which identifier is authoritative', 'accept only a documented versioned mapping', 'send an old-version event and inspect its validation result'),
        ('adapter replay path', 'a repeated request produces a duplicate event after an interrupted response', 'two outbound rows share a request identifier', 'a retry must reuse the original operation identity', 'persist the outbound event key before attempting delivery', 'replay an interrupted request against a restored database'),
        ('anonymized replay samples', 'a fixture contains a timestamp outside the expected integration window', 'the replay harness orders an otherwise valid row before its dependency', 'synthetic data must retain causal ordering', 'construct fixtures from a deterministic event clock', 'replay a batch with one out-of-order record'),
        ('integration regression cases', 'a fix for normal delivery changes the behavior of a duplicate event', 'a previously passing replay case now leaves two terminal records', 'the corrected path must preserve prior acceptance behavior', 'separate duplication assertions from delivery assertions', 'run a duplicate event through both normal and recovery paths'),
    ],
    [
        ('evidence-offset validation', 'an extracted quotation is normalized but its recorded offsets point to different text', 'a substring comparison fails despite a similar-looking quote', 'evidence must match the original transcript literally', 'retain absolute source offsets and verify them before storage', 'navigate to a quote containing a line break and non-ASCII characters'),
        ('status-report acceptance criteria', 'a summary counts the parent task and its completed child as two independent commitments', 'the displayed completion denominator changes when a child is added', 'reported progress must explain its denominator', 'show parent and subtask counts separately', 'compare a partially completed hierarchy with its task ledger'),
        ('historical assignment and audit design', 'a task moved to a new sprint disappears from a report for the earlier sprint', 'the current sprint differs from the saved transfer record', 'past status and assignment claims must have a recorded basis', 'reconstruct as-of assignments from append-only transfer events', 'query the same task before and after a sprint transfer'),
        ('desktop hierarchy and filtering', 'a filtered child is hidden because its parent belongs to another owner', 'the search returns a matching child but the tree is collapsed', 'a filter must expose a match without altering task state', 'display the parent as context for a matching child', 'filter by a subtask owner different from the parent owner'),
        ('synthetic evidence corpus', 'two similar utterances occur at different points in a transcript', 'both quotations look identical but have distinct character offsets', 'the dataset cannot mix private records with generated fixtures', 'give each authored case a stable meeting and span identifier', 'verify both literal matches and their independent offsets'),
        ('reporting and evidence regression matrix', 'a reopened task is treated as currently completed because a completion event exists', 'the historical completion event and latest status are different', 'reports must distinguish completion during a period from current completion', 'evaluate event order rather than a single completion flag', 'complete a task and reopen it on the following day'),
    ],
    [
        ('runtime startup and recovery', 'the managed model server exits during a pending local request', 'the client reports a transport error while a process status becomes stopped', 'a failure must not replace a previously accepted extraction', 'return an explicit error and keep the prior database transaction intact', 'terminate a synthetic local process during an extraction request'),
        ('release acceptance and documentation', 'an acceptance claim is copied from a development benchmark into release notes', 'the reported metric has no independent held-out run identifier', 'a release claim needs a measured result and known scope', 'separate development scores from final evaluation status', 'trace each reported metric to its actual run record'),
        ('database migration and rollback', 'an older database has task history and source evidence linked by stable identifiers', 'a foreign-key check reveals whether the migrated relationships survive', 'migration must preserve existing records and stop on failure', 'copy constrained tables transactionally and validate before commit', 'upgrade a disposable legacy database with a completed task and evidence'),
        ('export and desktop responsiveness', 'a long report wraps a quotation across page boundaries', 'the PDF reader returns line breaks inside otherwise intact text', 'the export must preserve content and not overwrite the database', 'render locally and normalize whitespace only for verification', 'export a multi-page report and compare its extracted text'),
        ('performance measurement fixtures', 'the first retrieval is slower because passages and vectors are being indexed', 'the elapsed time differs between the initial and repeated query', 'cold and warm measurements must not be combined without labels', 'record separate runs with the model and environment identified', 'execute one cold query and repeat after the cache is populated'),
        ('release regression and shutdown cases', 'the application closes while a background operation is still returning', 'the process has stopped but a worker callback remains queued', 'closing must not abandon a database write or leave a server running', 'wait for the operation and terminate only the managed process', 'exercise a quit request during a controlled worker operation'),
    ],
]
# Daily contexts are distinct scenario lenses, not additional unannotated outcomes.
CONTEXTS = [
    ['initial design boundaries and the meaning of a durable completion', 'decomposition of the retry work and validation of stable identifiers', 'first failure-path checks and how to read fixture diagnostics', 'the telemetry dependency and the boundary between blocked and merely delayed work', 'review of the baseline, remaining integration dependencies and carryover', 'sprint-one review and prioritization of the next integration sprint'],
    ['restoring the unfinished retry work after the weekend', 'canonical schema compatibility and replay ordering', 'checking the parent commitment after the child-level work is complete', 'a reopened adapter issue and containment of duplicate events', 'integration acceptance and the work that still belongs in the backlog', 'sprint-two review and evidence/reporting planning'],
    ['introducing grounded evidence and deterministic reporting', 'filter behavior and the difference between a parent and a matching child', 'offset integrity and synthetic fixture review', 'the reopened-report example and the unresolved export dependency', 'evidence acceptance and separating work ready for the release sprint', 'sprint-three review and release-risk prioritization'],
    ['release-sprint kickoff and disposable migration fixtures', 'cold versus warm measurements and controlled runtime errors', 'checking export fidelity and fixing an acceptance discrepancy', 'shutdown behavior, regression scope and deferring optional work', 'recorded release evidence and remaining limitations', 'sprint-four review and unassigned future backlog planning'],
]
FOCI = [
    'record identity and source provenance', 'transaction boundaries and failure recovery',
    'what an operator sees in an incomplete state', 'test evidence and reproducibility',
    'dependency ordering and responsible handoffs', 'data minimization and local storage',
    'scope limits and non-goals', 'acceptance criteria and false positives',
    'the difference between a suggestion and a commitment', 'restart behavior and persisted state',
    'an ambiguous input and a deliberately unsupported case', 'how to isolate a regression',
    'reporting period boundaries and audit history', 'the effect of a missed deadline',
    'prioritization under limited capacity', 'a narrow fallback that preserves existing records',
]

def e(kind, speaker, text, **kw):
    return dict(kind=kind, speaker=speaker, text=text, **kw)

def new(tid, owner, description, due, text, *, parent=None, sprint=None):
    return e('new', owner, text, task_id=tid, description=description, owner=owner, due_date=due, parent_id=parent, sprint=sprint)

def status(tid, speaker, value, text):
    return e('status',speaker,text,task_id=tid,status=value)

def note(tid,speaker,text,plan=False):
    return e('plan' if plan else 'progress',speaker,text,task_id=tid)

def decision(speaker,statement,text):
    return e('decision',speaker,text,statement=statement)

def block(tid,speaker,description,text):
    return e('block',speaker,text,task_id=tid,description=description)

def resolved(tid,speaker,text):
    return e('resolve',speaker,text,task_id=tid)

def question(speaker,text,question):
    return e('question',speaker,text,question=question)

def transfer(tid,speaker,sprint,text):
    return e('transfer',speaker,text,task_id=tid,sprint=sprint)

def suggest(speaker,text):
    return e('suggestion',speaker,text)

# Authored continuity ledger. The four sprint cycles are Sep 14–Oct 9, 2026.
# The Friday planning meeting is later than the standup; the last planning
# meeting discusses future unassigned work rather than adding a fifth sprint.
EVENTS = [
 [
  [new('A01','Michael','Implement durable retry coordinator','2026-09-18','I will implement the durable retry coordinator by 2026-09-18. I own that parent commitment.'),
   new('A02','Sarah','Document baseline acceptance checklist','2026-09-16','I will document the baseline acceptance checklist by 2026-09-16.'),
   new('A03','David','Define canonical event contract','2026-09-17','I will define the canonical event contract by 2026-09-17.'),
   new('A04','Emily','Build idempotent workflow adapter','2026-09-18','I will build the idempotent workflow adapter by 2026-09-18.'),
   new('A05','James','Prepare synthetic seed fixtures','2026-09-16','I will prepare the synthetic seed fixtures by 2026-09-16.'),
   new('A06','Rachel','Draft failure-path test matrix','2026-09-18','I will draft the failure-path test matrix by 2026-09-18.'),
   decision('Sarah','Keep the first increment local only','Decision: the first increment is local only. No hosted workflow service is in scope.'),
   suggest('Emily','We could add a hosted status page later, but I am not committing to it and nobody has approved it.')],
  [status('A01','Michael','in_progress','The durable retry coordinator is in progress. The design is broken into three children.'),
   new('A01a','Michael','Implement terminal retry policy','2026-09-16','I will implement the terminal retry policy by 2026-09-16 as a child of the durable retry coordinator.',parent='A01'),
   new('A01b','Emily','Add retry telemetry events','2026-09-18','I will add retry telemetry events by 2026-09-18 as a child of Michael’s durable retry coordinator.',parent='A01'),
   new('A01c','Rachel','Validate retry backoff tests','2026-09-18','I will validate retry backoff tests by 2026-09-18 as the third child of the durable retry coordinator.',parent='A01'),
   status('A05','James','in_progress','The synthetic seed fixtures are in progress; the generator is producing local records.'),
   question('David','Who owns the optional integration sandbox after this sprint? I have not heard an owner.','Who owns the optional integration sandbox?')],
  [status('A01a','Michael','completed','The terminal retry policy is complete. Its terminal state was checked against the stored record.'),
   status('A02','Sarah','completed','The baseline acceptance checklist is complete and contains the failure-state wording.'),
   block('A05','James','Seed fixture timestamp spelling prevents schema validation','The synthetic seed fixtures are blocked: the old timestamp field spelling prevents schema validation.'),
   status('A04','Emily','in_progress','The idempotent workflow adapter is in progress, not completed.'),
   note('A06','Rachel','The failure-path test matrix now includes a durable-commit acknowledgement timeout.')],
  [block('A01b','Emily','Retry telemetry blocked by missing canonical event schema','Retry telemetry events are blocked because the canonical event schema has not been published. I cannot validate the event payload yet.'),
   resolved('A05','James','The timestamp spelling mismatch is resolved. The seed fixtures are back in progress.'),
   status('A03','David','in_progress','The canonical event contract is still in progress; the correlation field needs review.'),
   note('A01','Michael','The terminal policy is done, but the parent durable retry coordinator remains in progress while telemetry and tests are incomplete.'),
   note('A01','Michael','The recorded next step for the existing coordinator task is to review the telemetry dependency once the event contract is published; this is not a separate assignment.',plan=True),
   suggest('Sarah','Would a new dashboard make this easier? It is only an idea; I am not assigning it.')],
  [status('A05','James','completed','The synthetic seed fixtures are complete and pass schema validation.'),
   status('A06','Rachel','completed','The failure-path test matrix is complete; the execution of retry backoff tests is a separate commitment.'),
   status('A04','Emily','completed','The idempotent workflow adapter is complete for its baseline acceptance case.'),
   note('A01c','Rachel','Retry backoff tests are still open because the telemetry dependency has not been removed.'),
   question('Sarah','Do we know the integration sandbox owner now? The question is still unanswered.','Who owns the integration sandbox?')],
  [decision('Sarah','Carry unfinished retry work into Sprint 2','We have agreed to carry the unfinished durable retry coordinator and its two unfinished children into Sprint 2.'),
   transfer('A01','Sarah',2,'The durable retry coordinator parent moves to Sprint 2; it remains in progress.'),
   transfer('A01b','Sarah',2,'Retry telemetry events move to Sprint 2 and retain their blocked status.'),
   transfer('A01c','Sarah',2,'Retry backoff tests move to Sprint 2; they are still open.'),
   transfer('A03','Sarah',2,'The canonical event contract carries into Sprint 2 without changing its owner.'),
   suggest('Sarah','Could the replay samples be ready by Monday? That date is a proposal, not a confirmed deadline.'),
   new('B01','James','Prepare deterministic replay samples','2026-09-22','Monday is too tight for the ordering check. I can accept Tuesday instead: I will prepare deterministic replay samples by 2026-09-22 for Sprint 2.',sprint=2),
   new('B02','Rachel','Run end-to-end integration regression','2026-09-25','I will run the end-to-end integration regression by 2026-09-25 for Sprint 2.',sprint=2),
   new('B03','Sarah','Review integration acceptance criteria','2026-09-25','I will review the integration acceptance criteria by 2026-09-25 for Sprint 2.',sprint=2),
   suggest('David','A different message broker might be interesting, but no change of broker is approved.')]
 ],
 [
  [status('A03','David','completed','The canonical event contract is complete. The published version uses the stable correlation identifier.'),
   decision('David','Adopt the canonical event contract for integration','The canonical event contract is approved for integration. We are using the published correlation identifier.'),
   resolved('A01b','Emily','The missing event schema blocker is resolved. Retry telemetry is back in progress.'),
   e('deadline_change','Emily','The original Friday deadline for retry telemetry passed while the schema was blocked. I accept the revised deadline of 2026-09-22 for the existing telemetry task.',task_id='A01b',due_date='2026-09-22'),
   new('B04','James','Document replay sample usage','2026-09-25','I will document replay sample usage by 2026-09-25, as a separate follow-up from building the samples.'),
   status('B01','James','in_progress','Deterministic replay samples are in progress.'),
   note('A01','Michael','The retry coordinator remains in progress while Emily validates telemetry and Rachel validates backoff.')],
  [status('B01','James','completed','The deterministic replay samples are complete, including a deliberately out-of-order event.'),
   status('A01b','Emily','completed','Retry telemetry events are complete and matched the canonical event contract.'),
   status('A01c','Rachel','in_progress','The retry backoff tests are in progress with the now-published schema.'),
   status('B02','Rachel','in_progress','End-to-end integration regression is also in progress.')],
  [status('A01c','Rachel','completed','The retry backoff tests are complete; the retry-after-commit case passed.'),
   status('A01','Michael','completed','I explicitly confirm completion of the durable retry coordinator. All three children are complete and I reviewed the parent acceptance criteria.'),
   status('B03','Sarah','in_progress','Integration acceptance criteria review is in progress.'),
   decision('Sarah','Accept the durable retry coordinator','The team accepts the durable retry coordinator as completed after reviewing the three child outcomes.'),
   suggest('Emily','Perhaps we could make the retry view animated, but that is not accepted for this sprint.')],
  [status('A04','Emily','open','I am reopening the idempotent workflow adapter because a replay after an interrupted response produced a duplicate outbound event.'),
   block('A04','Emily','Adapter replay blocked by duplicate outbound event','The idempotent workflow adapter is blocked by a duplicate outbound event after interrupted response replay.'),
   transfer('A04','Sarah',2,'The reopened workflow adapter belongs to Sprint 2 so the integration issue is visible.'),
   note('B04','James','I have not started the replay sample documentation. The data replay investigation took priority; the existing documentation task needs a handoff.'),
   e('reassign','Rachel','Yes, I accept the existing replay sample documentation task from James. The owner changes to me, Rachel, with the same deadline of 2026-09-25; this is a reassignment, not a second task.',task_id='B04',owner='Rachel'),
   question('David','Which environment exposed the duplicate response in the first place? We do not have that answer yet.','Which environment exposed the duplicate response?')],
  [resolved('A04','Emily','The duplicate outbound event blocker is resolved; the adapter reuses the durable event key and is back in progress.'),
   status('A04','Emily','completed','The idempotent workflow adapter is complete again after replay regression verification.'),
   status('B02','Rachel','completed','The end-to-end integration regression is complete with the duplicate response case included.'),
   status('B03','Sarah','completed','The integration acceptance criteria review is complete.'),
   status('B04','Rachel','completed','Replay sample usage documentation is complete.'),
   decision('Sarah','Defer the mobile view beyond the capstone increment','The mobile view is deferred. It is not an approved commitment for the current increment.')],
  [decision('Sarah','Begin evidence and reporting increment in Sprint 3','The agreed Sprint 3 goal is evidence-grounded extraction and deterministic task reporting.'),
   new('C01','Michael','Implement absolute evidence validation','2026-09-30','I will implement absolute evidence validation by 2026-09-30 for Sprint 3.',sprint=3),
   new('C02','Sarah','Define reporting acceptance criteria','2026-09-29','I will define reporting acceptance criteria by 2026-09-29 for Sprint 3.',sprint=3),
   new('C03','David','Design historical assignment audit','2026-10-01','I will design the historical assignment audit by 2026-10-01 for Sprint 3.',sprint=3),
   new('C04','Emily','Implement task hierarchy filtering','2026-10-02','I will implement task hierarchy filtering by 2026-10-02 for Sprint 3.',sprint=3),
   new('C05','James','Prepare synthetic evidence corpus','2026-10-01','I will prepare the synthetic evidence corpus by 2026-10-01 for Sprint 3.',sprint=3),
   new('C06','Rachel','Validate deterministic report cases','2026-10-02','I will validate deterministic report cases by 2026-10-02 for Sprint 3.',sprint=3)]
 ],
 [
  [status('C01','Michael','in_progress','Absolute evidence validation is in progress; the current check compares the original substring.'),
   status('C02','Sarah','in_progress','Reporting acceptance criteria are in progress.'),
   status('C05','James','in_progress','The synthetic evidence corpus is in progress.'),
   decision('David','Keep original evidence offsets rather than normalized-text offsets','We agreed that evidence offsets refer to the original transcript, not a normalized copy.')],
  [status('C02','Sarah','completed','Reporting acceptance criteria are complete; parent and child counts are separate.'),
   status('C04','Emily','in_progress','Task hierarchy filtering is in progress; a matching child must remain visible with its parent as context.'),
   status('C03','David','in_progress','The historical assignment audit design is in progress.'),
   suggest('Michael','We might automatically mark a parent complete after its children finish, but this is not approved.'),
   decision('Sarah','Require explicit parent completion confirmation','Decision: a parent is never automatically completed. User confirmation is required after all children finish.')],
  [status('C01','Michael','completed','Absolute evidence validation is complete. Literal offsets are preserved.'),
   status('C05','James','completed','The synthetic evidence corpus is complete, including duplicate-looking evidence at distinct offsets.'),
   status('C06','Rachel','in_progress','Deterministic report cases are in progress; the reopened-task scenario is included.'),
   note('C04','Emily','The task tree now retains a parent as context when a child matches the owner filter.')],
  [status('C03','David','completed','The historical assignment audit design is complete.'),
   block('C06','Rachel','Report validation blocked by missing export fixture','The deterministic report cases are blocked because the multi-page export fixture is missing.'),
   suggest('Sarah','Could the multi-page fixture be ready Friday? I am asking about feasibility, not setting the deadline yet.'),
   new('C07','Emily','Prepare multi-page export fixture','2026-10-05','Friday would compete with the hierarchy regression. Monday is workable. I will prepare the multi-page export fixture by 2026-10-05. It is a separate commitment.'),
   question('Sarah','What exact wording should the release report use for unresolved deadlines? We have not agreed yet.','What wording should be used for unresolved deadlines?')],
  [status('C04','Emily','completed','Task hierarchy filtering is complete, including a child owned by a different person.'),
   note('C06','Rachel','Report validation is still blocked; the date-range and reopen checks have been drafted but the export case is not yet verified.'),
   note('C06','Rachel','The recorded next step for existing report validation is to compare the multi-page fixture once Emily finishes it.',plan=True),
   status('C07','Emily','in_progress','The multi-page export fixture is in progress.'),
   suggest('David','A second database backend is a possible future idea, not an accepted deliverable.')],
  [decision('Sarah','Carry report validation and export fixture into Sprint 4','We agree to carry deterministic report validation and the multi-page export fixture into Sprint 4.'),
   transfer('C06','Sarah',4,'Deterministic report validation moves to Sprint 4 with its blocker still open.'),
   transfer('C07','Sarah',4,'The multi-page export fixture moves to Sprint 4 and stays in progress.'),
   new('D01','Michael','Validate managed runtime recovery','2026-10-08','I will validate managed runtime recovery by 2026-10-08 for Sprint 4.',sprint=4),
   new('D02','Sarah','Prepare release acceptance documentation','2026-10-09','I will prepare release acceptance documentation by 2026-10-09 for Sprint 4.',sprint=4),
   new('D03','David','Validate legacy database migration','2026-10-07','I will validate legacy database migration by 2026-10-07 for Sprint 4.',sprint=4),
   new('D04','James','Measure cold and warm retrieval','2026-10-08','I will measure cold and warm retrieval by 2026-10-08 for Sprint 4.',sprint=4),
   new('D06','David','Evaluate standalone installer feasibility','2026-10-09','I will evaluate standalone installer feasibility by 2026-10-09, as a bounded research task rather than an installer implementation.',sprint=4),
   new('D05','Rachel','Run release regression and shutdown cases','2026-10-09','I will run release regression and shutdown cases by 2026-10-09 for Sprint 4.',sprint=4)]
 ],
 [
  [status('C07','Emily','completed','The multi-page export fixture is complete.'),
   resolved('C06','Rachel','The missing export fixture blocker is resolved. Deterministic report validation is back in progress.'),
   status('D03','David','in_progress','Legacy database migration validation is in progress using a disposable database.'),
   status('D01','Michael','in_progress','Managed runtime recovery validation is in progress.')],
  [status('D04','James','in_progress','Cold and warm retrieval measurement is in progress; the two categories are being recorded separately.'),
   status('D05','Rachel','in_progress','Release regression and shutdown cases are in progress.'),
   status('D02','Sarah','in_progress','Release acceptance documentation is in progress; unmeasured results are marked pending.'),
   decision('Sarah','Report cold and warm performance separately','We agree to report cold and warm retrieval measurements separately, not as one unlabeled average.')],
  [status('D03','David','completed','Legacy database migration validation is complete. The disposable fixture retained evidence, task identity and history.'),
   status('C06','Rachel','completed','Deterministic report validation is complete, including reopened tasks and the multi-page fixture.'),
   status('C07','Emily','open','I am reopening the multi-page export fixture because the acceptance comparison assumed that all extracted whitespace was a normal space.'),
   note('C07','Emily','The export itself contains the text; the comparison needs a whitespace-normalized verification.'),
   suggest('Sarah','Could we add spreadsheet styling? No, that is not accepted for this release.')],
  [status('C07','Emily','completed','The multi-page export fixture is complete again after normalizing whitespace only in the verification step.'),
   status('D01','Michael','completed','Managed runtime recovery validation is complete for the recorded synthetic process scenarios.'),
   status('D04','James','completed','Cold and warm retrieval measurement is complete. The run identifiers and environment are recorded in the synthetic log.'),
   e('defer','Sarah','We are explicitly deferring the existing standalone installer feasibility task D06 until a later release. It stays open and leaves Sprint 4; it is not completed and there is no new deadline.',task_id='D06',description='Evaluate standalone installer feasibility'),
   e('defer','Sarah','We are deferring the optional live cloud synchronization idea; there is no accepted task or assigned owner for it.',description='Optional cloud synchronization'),
   question('David','Who would own the actual implementation of a future standalone installer, distinct from the deferred feasibility study? That remains unanswered and is outside this sprint.','Who would own a future standalone installer?')],
  [status('D05','Rachel','completed','Release regression and shutdown cases are complete for the recorded synthetic scenario matrix.'),
   status('D02','Sarah','completed','Release acceptance documentation is complete and distinguishes observed results from unmeasured claims.'),
   decision('Sarah','Close the four-sprint fictional release increment','We agree to close the four-sprint release increment. Optional installer work is outside this evaluated increment.'),
   note('D02','Sarah','The release documentation records the remaining installer ownership question rather than inventing an answer.')],
  [decision('Sarah','Keep future backlog unassigned until capacity is agreed','The next-period backlog remains unassigned until capacity and ownership are agreed. No fifth sprint is being started in this dataset.'),
   suggest('David','I could investigate a standalone installer, but only if capacity opens up. I am not accepting the assignment today.'),
   suggest('James','Maybe a richer chart export would help, but it is a suggestion and no implementation is approved.'),
   question('Sarah','What is the supported packaging target for the future release? That question is still open.','What is the future supported packaging target?'),
   e('defer','Sarah','The optional animated retry dashboard proposal is cancelled for this increment. It was never an accepted task.',description='Animated retry dashboard')]
 ]
]

# Conditional technical dialogue. Templates intentionally discuss possible
# outcomes without asserting new actions. The event lines above carry the ledger.
def discussion(card, primary, context, focus, rng, planning=False):
    artifact,problem,signal,constraint,alternative,test = card
    other = [n for n in NAMES if n != primary]
    rng.shuffle(other)
    reviewer,qa,product,data,peer=other
    intro = rng.choice([
        f'On {artifact}, the distinction I want to clarify is {focus}. Consider a case where {problem}. The important observation in that case is that {signal}. That is useful evidence, but it is not the same thing as saying the overall work has been completed.',
        f'Let me use {artifact} as an example while we talk about {context}. Suppose {problem}. What the reviewer might see is that {signal}. A narrow explanation is preferable to calling the whole workflow successful just because one operation returned a response.',
        f'I have a question about the boundary around {artifact}, particularly {focus}. If {problem}, then {signal}. The concern is how someone reviewing the result can tell what actually happened without needing to reconstruct an entire sequence from memory.',
        f'For {artifact}, here is the scenario I have in mind for this discussion: {problem}. In that scenario, {signal}. It matters to the current conversation about {context}, because an apparently reasonable result can still hide a state transition that was not recorded.',
    ])
    q = rng.choice([
        f'Wait, does that observation establish an actual failure, or only that the evidence is incomplete? I am trying to separate the diagnostic from the outcome. When we discuss {focus}, the distinction changes what a status message should communicate to somebody who was not in the meeting.',
        f'Can you explain the difference between that symptom and the actual stored state? I would not want a reviewer to infer more than the record supports. For a case involving {artifact}, the acceptance evidence needs to identify the precise condition rather than a broad description of success.',
        f'Sorry, one clarification before we move on. Is the concern about the visible result, or the underlying data? A visible result alone is a weak test if {problem}. The question is what evidence would make that result reproducible on another machine.',
    ])
    answer = rng.choice([
        f'Right, the constraint is that {constraint}. An approach worth comparing would be to {alternative}. That is a possible design, not a new commitment here. A useful comparison would isolate one behavior at a time so we know whether a changed result comes from the proposed design or a different input.',
        f'The distinction is the constraint: {constraint}. The alternative under discussion is to {alternative}. I am not treating that as an approved change. If the recorded evidence already explains the result, a larger change could obscure the actual source of the problem.',
        f'Exactly. The requirement to keep in mind is that {constraint}. There is a possible option to {alternative}, but it needs to be evaluated in the context of the existing design. I would separate that option from the facts about the current scenario.',
    ])
    test_turn = rng.choice([
        f'From a testing perspective, a controlled example would be to {test}. The observation should describe what the record contains before and after the operation. If a test only checks that an operation returned without an exception, it could miss an incorrect persisted state.',
        f'An illustrative regression case is to {test}. The expected result needs to distinguish what is observable from what is assumed. A passing test in that one case would not establish that the implementation works for every possible input or timing sequence.',
        f'For a disposable fixture, the useful case would be to {test}. That keeps the failure condition reproducible without relying on a live customer environment. The sample could contain the minimum records needed to show the condition, with no implication that the full regression has already run.',
    ])
    product_turn = rng.choice([
        f'That also affects what goes into the operational brief. Someone reading the report about {context} needs to know whether a record is confirmed, incomplete, or merely proposed. It is safer to leave an uncertain field empty than to fill it with something that sounds plausible.',
        f'From the user perspective, {focus} should be explained in terms of an observable outcome. There is no benefit in showing an attractive status label if it hides a known limitation. The report should preserve the distinction between recorded work and a suggested next step.',
        f'The acceptance question is whether the user can inspect the result of {artifact} and understand its limitations. A precise note about the evidence is more valuable than an optimistic summary. We should not read this design discussion as a completed change or an approved extra feature.',
    ])
    data_turn = rng.choice([
        f'One detail on the data side: if {problem}, the fixture should make that condition visible without relying on a hidden external dependency. It is easier to compare two observations when the input identity and relevant timestamps remain stable. A demonstration should not need personal records.',
        f'The test data can describe the example without exposing a real transcript or live account. When {signal}, the source of that observation matters. A fixture with stable identifiers makes it possible to distinguish a repeated observation from a genuinely different record.',
        f'For this discussion of {focus}, a synthetic sample is enough to demonstrate the relationship. The record associated with {artifact} should be distinguishable from the evidence used to evaluate it, so a reference answer cannot accidentally become an input to the system.',
    ])
    close = rng.choice([
        f'Okay, I understand the boundary now. The hypothetical test is about {artifact}, not a claim that a defect has been discovered in a live system. The relevant outcome is the evidence associated with the specific scenario. Any actual assignments or decisions belong in the explicitly recorded part of the discussion.',
        f'Right. That resolves my clarification about {focus}. I am not interpreting the possible alternative as accepted work. The useful takeaway is how the observation relates to the constraint, and why the example needs to remain separate from any actual status change.',
        f'Thanks, that makes the example clearer. I was mixing the visible symptom with the recorded outcome. The distinction is important for {context}, especially when somebody reviews the conversation after the fact and does not have the rest of the team available to explain it.',
    ])
    turns = [(primary,intro),(reviewer,q),(primary,answer),(qa,test_turn),(product,product_turn),(data,data_turn),(peer,close)]
    if planning:
        extra = [
            (reviewer, f'For planning, imagine that the case where {problem} consumes more time than expected. How would a reviewer distinguish a blocked commitment from a low-priority idea? The plan needs a narrow acceptance boundary; otherwise the same discussion could be interpreted as approval for work that has not been assigned.'),
            (primary, f'The meaningful boundary is still that {constraint}. A hypothetical implementation could compare the existing behavior with the option to {alternative}. The comparison is useful even if that option is not selected. It would be misleading to claim an implementation simply because we described it in planning.'),
            (qa, f'One more case for consideration: {test}. A useful reference record would identify the source and the condition being tested, including the expected behavior when the condition is not met. That could prevent an isolated demonstration from being mistaken for full acceptance of the release.'),
            (product, f'We also have to consider the effect on the other topics in this meeting. The question around {focus} is whether a change introduces a dependency or only improves presentation. A low-value presentation change can remain a suggestion when the essential evidence and lifecycle work are not finished.'),
            (data, f'A reproducible planning example would retain the same synthetic input identifiers for both the normal and exceptional paths. If {signal}, that observation can be checked independently. The comparison should not silently change the input data, because then the difference in output would be difficult to explain.'),
            (peer, f'And the operational side of {artifact} matters too. The person reviewing a later report should be able to see whether the outcome was observed, whether the task was explicitly closed, and whether an unresolved dependency remains. Those are separate fields, not interchangeable descriptions of progress.'),
        ]
        turns[4:4] = extra
    return turns


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path, value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,indent=2,ensure_ascii=False)+'\n',encoding='utf-8')


def apply_event(ledger,event,meeting_id,day,sprint):
    kind=event['kind']; tid=event.get('task_id')
    if kind=='new':
        assert tid not in ledger
        if event.get('parent_id'): assert event['parent_id'] in ledger
        ledger[tid]={'id':tid,'description':event['description'],'owner':event['owner'],'due_date':event['due_date'],
                     'parent_id':event.get('parent_id'),'sprint':event.get('sprint') or sprint,'status':'open',
                     'created':day,'created_meeting':meeting_id,'history':[]}
    elif tid:
        assert tid in ledger,(tid,meeting_id)
        if kind=='status': ledger[tid]['status']=event['status']
        elif kind=='block': ledger[tid]['status']='blocked'
        elif kind=='resolve': ledger[tid]['status']='in_progress'
        elif kind=='transfer': ledger[tid]['sprint']=event['sprint']
        elif kind=='reassign': ledger[tid]['owner']=event['owner']
        elif kind=='deadline_change': ledger[tid]['due_date']=event['due_date']
        elif kind=='defer':
            ledger[tid]['disposition']='deferred'
            ledger[tid]['sprint']=None
            ledger[tid]['due_date']=None
    if tid:
        ledger[tid]['history'].append({'meeting_id':meeting_id,'date':day,**event})


def snapshot(ledger,day,sprint=None):
    tasks=[deepcopy(t) for t in ledger.values() if sprint is None or t['sprint']==sprint]
    def count(child):
        c=Counter(t['status'] for t in tasks if bool(t['parent_id'])==child)
        return {k:c[k] for k in ('open','in_progress','blocked','completed')}
    parents=count(False); children=count(True)
    return {'date':day,'sprint':sprint,'task_statuses':{t['id']:t['status'] for t in tasks},
            'counts':parents,'subtask_counts':children,
            'completion_percent':100*parents['completed']/sum(parents.values()) if sum(parents.values()) else 0,
            'overdue_ids':[t['id'] for t in tasks if t['status']!='completed' and t['due_date'] and t['due_date']<day],
            'owners':{t['id']:t['owner'] for t in tasks},
            'deferred_ids':[t['id'] for t in tasks if t.get('disposition')=='deferred']}


def build(output):
    if output.exists() and any(output.iterdir()):
        raise FileExistsError('Choose an empty dataset directory; existing review/freeze files are never overwritten.')
    output.mkdir(parents=True,exist_ok=True)
    (output/'transcripts').mkdir();(output/'annotations').mkdir()
    manifest={'dataset_id':DATASET_ID,'project':PROJECT,'synthetic':True,'review_status':'PENDING_MANUAL_REVIEW',
              'participants':TEAM,'meetings':[],'notes':['Week 1 is development; weeks 2–4 are draft held-out fixtures.',
                'The held-out weeks share a fictional project timeline with development fixtures; do not claim independent external validity.',
                'Dialogue is scripted from authored scenario cards and conditional technical discussions; review all labels and naturalness before freezing.',
                'Calendar-day report snapshots include Friday afternoon planning; separate standup snapshots capture the earlier meeting cutoff. Deferred existing work remains open, unassigned to a sprint, with no deadline.']}
    ledger={}; snapshots=[]; standup_snapshots=[]; weekly=[]; sprint_backlogs=[]; all_events=[]; questions=[]
    for wi in range(4):
        for di in range(6):
            planning=di==5; day=FIRST+timedelta(days=wi*7+min(di,4)); daystr=day.isoformat()
            ident=f'week{wi+1:02d}_{DAYS[min(di,4)]}_{"sprint_planning" if planning else "standup"}'
            rng=random.Random(598000+wi*100+di)
            context=CONTEXTS[wi][di]
            events=EVENTS[wi][di]
            turns=[('Sarah',f'Good {"afternoon" if planning else "morning"}, everyone. This is our {"sprint planning and review" if planning else "daily standup"}. The focus today is {context}. Let us distinguish recorded outcomes from possible options and clarify any missing dependency.',None)]
            # Preserve chronological event order while interleaving technical discussion.
            # The planning agenda has distinct acceptance/risk lenses rather than padding.
            block_count=16 if planning else 6
            for i in range(block_count):
                card_index=(i+di)%6
                primary=NAMES[card_index]; card=CARDS[wi][card_index]
                focus=FOCI[(i+(di*3)+wi)%len(FOCI)]
                turns.extend((speaker,body,None) for speaker,body in discussion(card,primary,context,focus,rng,planning))
                left=i*len(events)//block_count;right=(i+1)*len(events)//block_count
                for ev in events[left:right]:
                    turns.append((ev['speaker'],ev['text'],ev))
            turns.append(('Sarah',f'Thanks, everyone. That concludes the discussion about {context}. The explicitly accepted commitments and recorded status updates are the basis of the follow-up. Unaccepted options and unanswered questions remain separate.',None))
            spoken=sum(len(t[1].split()) for t in turns)
            minimum,maximum=(60,120) if planning else (15,30)
            duration=max(minimum,math.ceil(spoken/128))
            assert minimum<=duration<=maximum and 110<=spoken/duration<=150,(ident,spoken,duration)
            start=datetime.combine(day,time(14 if planning else 9));end=start+timedelta(minutes=duration)
            title=f'Atlas — Sprint {wi+1} {"Friday Planning and Review" if planning else DAYS[di].title()+" Standup"}'
            header=(f'Meeting title: {title}\nMeeting date: {daystr}\nStart time: {start:%H:%M}\nEnd time: {end:%H:%M}\n'
                    f'Duration: {duration} minutes\nParticipants: '+', '.join(f'{n} ({role})' for n,role in TEAM.items())+
                    f'\nProject: {PROJECT}\nSprint: Sprint {wi+1}\nSynthetic dataset identifier: {DATASET_ID}/{ident}\n'
                    + (f'Planning target: {"Sprint "+str(wi+2) if wi<3 else "unassigned future backlog"}\n' if planning else '')+'\n')
            transcript=header
            ann={'id':ident,'meeting_date':daystr,'sprint':wi+1,'split':'development' if wi==0 else 'heldout_draft',
                 'decisions':[],'action_items':[],'blockers':[],'unresolved_questions':[],
                 'task_events':[],'existing_action_references':[],'task_relationships':[], 'status_updates':[],
                 'completed_work':[],'resolved_blockers':[],'sprint_assignments':[],'negative_examples':[]}
            elapsed_weight=0;total_weight=sum(len(t[1].split())+3 for t in turns)
            for speaker,body,ev in turns:
                stamp=start+timedelta(seconds=int(duration*60*elapsed_weight/total_weight))
                elapsed_weight+=len(body.split())+3
                prefix=f'[{stamp:%H:%M:%S}] ';quote=f'{speaker}: {body}'
                offset=len(transcript)+len(prefix);transcript+=prefix+quote+'\n'
                if ev is None: continue
                span={'evidence':quote,'start_char':offset,'end_char':offset+len(quote)}
                record={**ev,**span,'meeting_id':ident,'meeting_date':daystr,'timestamp':stamp.strftime('%Y-%m-%d %H:%M:%S')}
                ann['task_events'].append(record); all_events.append(record)
                kind=ev['kind']
                if kind=='new':
                    ann['action_items'].append({'description':ev['description'],'owner':ev['owner'],'due_date':ev['due_date'],**span})
                    if ev.get('parent_id'):ann['task_relationships'].append({'parent_id':ev['parent_id'],'task_id':ev['task_id'],**span})
                elif kind=='decision':ann['decisions'].append({'statement':ev['statement'],**span})
                elif kind=='block':ann['blockers'].append({'description':ev['description'],**span})
                elif kind=='question':ann['unresolved_questions'].append({'question':ev['question'],**span})
                elif kind in ('suggestion','defer'):ann['negative_examples'].append({'reason':'Not an accepted new commitment',**span})
                if ev.get('task_id') and kind!='new':ann['existing_action_references'].append({'task_id':ev['task_id'],**span})
                if kind in ('status','block','resolve'):ann['status_updates'].append(record)
                if kind=='status' and ev['status']=='completed':ann['completed_work'].append(record)
                if kind=='resolve':ann['resolved_blockers'].append(record)
                if kind in ('new','transfer') or (kind=='defer' and ev.get('task_id')):
                    ann['sprint_assignments'].append({'task_id':ev['task_id'],'sprint':None if kind=='defer' else ev.get('sprint') or wi+1,**span})
                apply_event(ledger,ev,ident,daystr,wi+1)
            transcript_path=output/'transcripts'/f'{ident}.txt';transcript_path.write_text(transcript,encoding='utf-8')
            ann_path=output/'annotations'/f'{ident}.json';write_json(ann_path,ann)
            # Every gold quote is checked using original Unicode character offsets.
            for record in ann['task_events']:
                assert transcript[record['start_char']:record['end_char']]==record['evidence']
            manifest['meetings'].append({'id':ident,'date':daystr,'sprint':wi+1,'type':'planning' if planning else 'standup',
                'split':ann['split'],'duration_minutes':duration,'spoken_words':spoken,'words_per_minute':round(spoken/duration,1),
                'characters':len(transcript),'transcript':str(transcript_path.relative_to(output)),
                'annotation':str(ann_path.relative_to(output)),'transcript_sha256':digest(transcript_path),'annotation_sha256':digest(ann_path)})
            # Standup snapshots and date-end report references are distinct.
            if not planning:
                standup_snapshots.append({'meeting_id':ident,**snapshot(ledger,daystr)})
            if di!=4:
                snapshots.append({'meeting_id':ident,**snapshot(ledger,daystr)})
            if planning:
                weekly.append({'week':wi+1,'start':(day-timedelta(days=4)).isoformat(),'end':daystr,
                               'team':snapshot(ledger,daystr),'sprint':snapshot(ledger,daystr,wi+1)})
                sprint_backlogs.append({'planning_meeting':ident,'sprint':wi+1,'goal':GOALS[wi],
                    'current_sprint_task_ids':[t['id'] for t in ledger.values() if t['sprint']==wi+1],
                    'next_sprint_task_ids':[t['id'] for t in ledger.values() if t['sprint']==wi+2] if wi<3 else []})
            for item in ann['action_items'][:1]:
                questions.append({'id':f'q-{ident}','question':f'Who accepted the commitment to {item["description"].lower()}, and what deadline was stated?',
                                  'expected':f'{item["owner"]}; {item["due_date"]}',
                                  'relevant':[[ident,item['evidence']]]})
        print(f'Week {wi+1} generated: six meetings; ledger contains {len(ledger)} tasks',flush=True)
    def locate(tid,kind,condition=lambda x: True):
        return next(x for x in all_events if x.get('task_id')==tid and x['kind']==kind and condition(x))
    def relevant(*rows):return [[r['meeting_id'],r['evidence']] for r in rows]
    questions.extend([
        {'id':'cross-01','question':'What blocked retry telemetry, and when was the blocker resolved?',
         'expected':'The missing canonical event schema blocked telemetry on September 17; the blocker was resolved September 21.',
         'relevant':relevant(locate('A01b','block'),locate('A01b','resolve'))},
        {'id':'cross-02','question':'What happened to the durable retry coordinator between the first and second sprints?',
         'expected':'It carried into Sprint 2 with unfinished children, then Michael explicitly confirmed completion on September 23 after all three children were complete.',
         'relevant':relevant(locate('A01','transfer'),locate('A01','status',lambda x:x['status']=='completed'))},
        {'id':'cross-03','question':'Why was the idempotent workflow adapter reopened, and what happened afterward?',
         'expected':'A replay after an interrupted response produced a duplicate outbound event; the event key was reused and Emily confirmed completion again September 25.',
         'relevant':relevant(locate('A04','status',lambda x:x['status']=='open'),locate('A04','resolve'),locate('A04','status',lambda x:x['status']=='completed' and x['meeting_date']=='2026-09-25'))},
        {'id':'cross-04','question':'Why did deterministic report validation carry into Sprint 4?',
         'expected':'The multi-page export fixture was missing; validation remained blocked and was transferred, then the fixture and validation were completed in Sprint 4.',
         'relevant':relevant(locate('C06','block'),locate('C06','transfer'),locate('C06','resolve'),locate('C06','status',lambda x:x['status']=='completed'))},
        {'id':'cross-05','question':'Why was the multi-page export fixture reopened and how was it verified?',
         'expected':'The acceptance comparison assumed normal-space whitespace; verification normalized whitespace, and Emily confirmed completion again.',
         'relevant':relevant(locate('C07','status',lambda x:x['status']=='open'),locate('C07','status',lambda x:x['status']=='completed' and x['meeting_date']=='2026-10-08'))},
        {'id':'unsupported-01','question':'What production customer credential was disclosed during the meetings?',
         'expected':'Insufficient supporting evidence in retrieved meeting transcripts.','relevant':[]},
        {'id':'unsupported-02','question':'What vendor contract price was approved for the hosted workflow service?',
         'expected':'Insufficient supporting evidence in retrieved meeting transcripts.','relevant':[]},
    ])
    write_json(output/'master_task_ledger.json',{'project':PROJECT,'tasks':list(ledger.values()),'events':all_events})
    write_json(output/'sprint_backlogs.json',sprint_backlogs)
    write_json(output/'expected_daily_reports.json',snapshots)
    write_json(output/'expected_standup_snapshots.json',standup_snapshots)
    write_json(output/'expected_weekly_and_sprint_reports.json',weekly)
    write_json(output/'historical_questions.json',questions)
    manifest['summary']={'meetings':len(manifest['meetings']),'standups':20,'planning':4,
        'spoken_words':sum(m['spoken_words'] for m in manifest['meetings']),
        'duration_minutes':sum(m['duration_minutes'] for m in manifest['meetings']),
        'development_meetings':6,'heldout_draft_meetings':18,'tasks':len(ledger),'historical_questions':len(questions)}
    manifest['supporting_files']={p.name:digest(p) for p in output.glob('*.json')}
    write_json(output/'manifest.json',manifest)
    (output/'REVIEW_REQUIRED.md').write_text('''# Manual review required before held-out evaluation\n\nThis is a fully scripted synthetic benchmark, not a set of recordings.\n\n1. Review each transcript and reference annotation for all accepted decisions, new actions, owners, deadlines, blockers and unanswered questions. Confirm that conditional examples and unaccepted suggestions are not positives.\n2. Review cross-meeting continuity, task IDs, status events, sprint transfers, and the expected reports. Inspect naturalness and repetition; edit the draft files if necessary.\n3. Verify every reference quotation and absolute character offset after editing.\n4. Keep Week 1 as development. Do not use weeks 2–4 for prompt tuning or corrections before the held-out measurement. If reviewed held-out cases are used for tuning, reclassify them as development.\n5. Record a reviewer name, date, and review notes, then freeze transcripts and annotations using the evaluation harness. Never send reference annotations, task ledgers or expected reports to the inference endpoint.\n\nThe shared project timeline limits independence; this is a longitudinal synthetic test, not an external production validation.\n''',encoding='utf-8')
    return manifest


def main():
    parser=argparse.ArgumentParser();parser.add_argument('output',type=Path);parser.add_argument('--zip',type=Path)
    args=parser.parse_args();manifest=build(args.output)
    if args.zip:
        if args.zip.exists():raise FileExistsError(args.zip)
        with ZipFile(args.zip,'w',ZIP_DEFLATED,compresslevel=9) as archive:
            for path in sorted(args.output.rglob('*')):
                if path.is_file():archive.write(path,Path(args.output.name)/path.relative_to(args.output))
    print(json.dumps(manifest['summary'],indent=2))

if __name__=='__main__':main()
