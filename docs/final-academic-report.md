# Meeting-to-Action Assistant
## Evaluating local language models for evidence-grounded meeting intelligence

Michael Schemer | Maryville University | DSCI 598 Capstone Project | December 2026

### Abstract

This project investigates whether a locally hosted language model can identify confirmed decisions and actionable commitments in meeting transcripts while distinguishing them from suggestions, routine discussion and unresolved issues. A Python desktop application combines local Qwen inference, evidence validation, SQLite task tracking and deterministic reporting. A longitudinal synthetic corpus provides development and candidate held-out extraction cases and historical retrieval questions. Managed lexical and dense retrieval completed 28 question runs without processing errors in the final pre-desktop-correction benchmark. Mean recall@5 favored lexical retrieval (52.78% versus 29.86%). A final software regression checkpoint passed 142 tests, and the student confirmed eight prioritized corrective desktop scenarios. These findings demonstrate a working local workflow but not reliable autonomous interpretation of all meeting dialogue.

### 1. Problem and research question

Meeting transcripts contain decisions, commitments, proposals, completed work and conversational filler. A summary can misrepresent a proposal as an approved decision or assign an action to an individual who did not accept it. The research question is: How accurately can a local LLM identify confirmed decisions and actionable commitments in unstructured meeting transcripts, particularly when statements are ambiguous or implied?

The practical objective is a desktop assistant that preserves supporting evidence, provides a reviewable operational brief, and maintains task state independently from model-generated text.

### 2. Design and implementation

The application uses Python 3.12, PySide6, SQLite and llama.cpp. Qwen3.5-4B-Q4_K_M is the primary generation model; Qwen3.5-0.8B was an earlier research baseline. BGE-small-en-v1.5-Q8_0 is the optional embedding model. All inference runs on localhost. The desktop owns generation startup and shutdown and starts embeddings on demand for dense retrieval; the evaluation runner manages its own model servers.

The extraction pipeline reads TXT, DOCX or text-based PDF, splits long transcripts into overlapping windows and requests structured outcomes. Schema validation, bounded retries, literal quotation checks, semantic checks and conservative deduplication reduce malformed or unsupported outputs. Evidence is stored with absolute character offsets. Exact evidence is necessary but not sufficient for semantic correctness.

A separate task subsystem supports one-level subtasks, independent owners and deadlines, project/sprint assignments, audited status changes, progress notes and plans. Reports reconstruct recorded state using deterministic SQL-backed logic rather than asking a model to calculate task totals. A narrowly defined owner-assignment search uses task records directly. Other historical searches retrieve passages and generate extractive answers. The final desktop corrections are not included in the earlier comparative RAG experiment.

### 3. Data and methodology

The Week 8 synthetic Atlas corpus contains 24 scripted meetings, including 20 standups and four planning meetings, 93,817 spoken words, 743 scripted minutes, 26 tracked tasks and 14 historical questions. Six meetings were allocated to development and 18 to candidate held-out extraction. The longitudinal design intentionally includes ongoing tasks, changes of ownership, blockers, transfers and ambiguous dialogue. It does not represent a random sample of actual meetings.

Annotations identify expected decisions, actions, blockers and questions with source quotations and offsets. Reference annotations and expected reports are not sent to inference. The evaluation harness validates offsets and records frozen hashes for held-out runs. Reproducing the historical run requires the actual reviewed/frozen dataset; the generated draft is not a substitute.

Extraction is assessed using exact normalized text and separate one-to-one semantic adjudication. Precision = TP/(TP+FP), recall = TP/(TP+FN), F1 = 2PR/(P+R). Semantic equivalence requires matching operational meaning, not merely overlapping words. Review provenance is recorded and assistant-adjudicated results remain provisional unless the student confirms them. Schema compliance, rejected evidence and retained quotation validity are tracked independently.

Historical search compares lexical cosine and dense local embeddings using the same 14 questions and top-five retrieval budget. Recall@5 measures the proportion of expected relevant passages recovered for answerable cases. Citation validity measures literal grounding, not answer relevance. Unsupported cases and answer correctness require separate review. Latency includes retrieval and generation; dense cache creation affects comparisons.

Software verification uses automated regression tests and student-executed macOS acceptance. Reporting evaluation replays authored lifecycle events via the production task APIs and compares deterministic report snapshots to expected records. It does not establish that the LLM can independently infer all lifecycle events.

### 4. Results

#### 4.1 Extraction

The historical Week 5 four-meeting development experiment achieved student-confirmed semantic precision, recall and F1 of 1.000 (7 TP, 0 FP, 0 FN) after deterministic corrections; its strict normalized-text F1 was 0.000. It is not a held-out result. Earlier archived notebook experiments separately report provisional semantic F1 of 0.500 for 0.8B and 1.000 for 4B on four development cases, and 0.824 for 4B on six challenge cases (7 TP, 1 FP, 2 FN). Raw notebook predictions were lost and these notebook scores were not student-confirmed; see benchmarks/20261209T212431Z-fd554618/metrics.json.

The Week 8 six-meeting batched development run processed all six meetings, achieved 13/13 structurally valid segments, retained 33/33 valid evidence quotations and produced strict F1 of 0.080. Mean short-meeting time was 8.46 seconds and the long meeting took 68.12 seconds. Structural validity and low exact-match F1 can coexist because output wording and reference wording differ; semantic review is still necessary.

A previously reported 18-meeting extraction run processed 18/18 cases, with 39/39 structural segments and 77/77 retained evidence quotations. Reported strict F1 was 0.0962; the provisional assistant-adjudicated result was 22 matches among 77 retained predictions and 30 references (precision 28.57%, recall 73.33%, F1 41.12%). Original prediction files and final human adjudication are not present in the accessible repository; these numbers must be treated as reported, provisional observations rather than independently reproduced final scores. The substantial false-positive burden is a central limitation.

#### 4.2 Historical retrieval

Managed benchmark rag_managed02, revision 1d1ccb8, student-reported terminal results:

| Metric | Lexical | Dense |
|---|---:|---:|
| Executed questions | 14/14 | 14/14 |
| Processing errors | 0 | 0 |
| Mean recall@5 (12 answerable cases each) | 52.78% | 29.86% |
| Literal citations valid | 15/15 | 12/12 |
| Mean retrieval | 23.34 ms | 263.20 ms |
| Mean generation | 1.225 s | 1.116 s |
| Abstentions | 2 | 4 |

Both modes completed in approximately 36 seconds combined. Earlier rag_comparison01 had one dense generation-format error and provisional strict semantic correctness of 6/14 lexical and 4/14 dense. These semantic scores are from an earlier run, not rag_managed02. The later schema retry removed the observed format failure in the managed run, but semantic accuracy was not newly adjudicated. Citation validity does not establish that a quoted passage answers the question.

Lexical retrieval is the default because it had higher observed recall and lower retrieval overhead in this corpus. Dense remains selectable; the data do not support a universal claim that lexical retrieval is superior.

#### 4.3 Reporting and software acceptance

A previously reported deterministic reporting evaluation passed 48/48 expected snapshots; raw report comparison artifacts are not in the accessible repository and should be retained with the submission. The result concerns authored events, not end-to-end AI extraction.

At revision 1815b25 the student reported 142 automated tests passed in 1.53 seconds. Initial desktop acceptance exposed dialog ownership failures and missing or inaccessible task, search and export controls. Corrective tests and application changes were followed by eight successful student-confirmed checks: project/sprint creation, parent/subtask creation, notes/plans, Michael assignment lookup, unsupported approval question, persisted retrieval preference, sprint report/CSV and model shutdown. The complete original 55-case plan was not rerun. The final installation utilities were added afterward and still require local verification.

### 5. Discussion

A local LLM can generate useful evidence-backed meeting outcomes, but detecting commitments remains difficult when acceptance is implied or spread across dialogue. An exact quotation may support an incorrect classification, and a valid JSON envelope may contain irrelevant items. These failure modes motivate a workflow in which humans inspect evidence and manage tracked tasks explicitly.

The longitudinal RAG experiment exposes incomplete retrieval, particularly across meetings. Lexical retrieval performed better than the tested embedding configuration, while dense retrieval had higher overhead. The difference may reflect corpus terminology, chunking, model choice and cache construction. The experiment does not isolate these causes.

Deterministic reporting separates reliable database operations from uncertain model interpretation. This separation also permits task work without generation inference. The acceptance defects show why successful unit tests cannot replace real desktop testing.

### 6. Ethics, privacy and limitations

The system runs inference locally and does not send meeting information to a cloud model. Nevertheless, meeting transcripts may contain personal or confidential information; users must obtain appropriate authorization, protect local files and limit retention. The application is not an access-control or encryption system. False commitments can cause inappropriate accountability decisions; source evidence and human review are essential. The system should not autonomously assign disciplinary consequences or send externally binding commitments.

The corpus is scripted and shares a single project timeline; model and embedding comparisons are limited; semantic adjudication is partly provisional; original raw artifacts for some reported experiments are unavailable in the accessible repository; the final UI revision has not undergone a fresh held-out benchmark or all original acceptance cases. No claims of production generalization, comprehensive semantic accuracy or production readiness are made.

### 7. Conclusion and future work

The project delivers a functioning local desktop prototype that connects evidence-grounded extraction, historical search and deterministic task reporting. The results support practical human-supervised use, not autonomous meeting interpretation. Future research should use independent real-world transcripts with consent, multiple adjudicators, improved relevance evaluation, hybrid retrieval and controlled cold/warm performance measurements. Additional features are deferred beyond the capstone.

### References and reproducibility materials

- Project repository: docs/week5.md, docs/week6.md, docs/week8.md; archived benchmark metrics and labeled fixtures; evaluation and reporting scripts.
- Qwen model distribution: https://huggingface.co/unsloth/Qwen3.5-4B-GGUF
- BGE embedding distribution: https://huggingface.co/ggml-org/bge-small-en-v1.5-Q8_0-GGUF
- llama.cpp: https://github.com/ggml-org/llama.cpp
- SQLite: https://sqlite.org/
- PySide6: https://doc.qt.io/qtforpython-6/

These software and internal references document the implementation; the report does not claim a comprehensive external literature review.
