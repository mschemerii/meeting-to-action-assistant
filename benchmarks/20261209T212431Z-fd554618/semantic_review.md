## 10. Post-run semantic review and final results

**Execution record:** `20261209T212431Z-fd554618` (December 9, 2026, UTC). The preceding code cells and outputs are preserved from the executed notebook. This review was performed afterward using the saved reference/prediction tables, source transcripts, database displays and item counts. It is an assistant-adjudicated, provisional review, not an independently human-reviewed result or a new inference run. The notebook formatter truncated some displayed strings; exact raw predictions were not attached. The original labels, models, prompts, and generated outputs have not been changed.

### 10.1 Extraction semantic adjudication

Each predicted item was judged against the reference meaning within its meeting and category. The first identifiable matching item is credited once. Extra predictions remain unmatched under the frozen reference; missing reference items count as false negatives. No source-anchor score was simply substituted for a semantic score. In this particular run the visible semantic match counts agree with the source-anchor diagnostic. A few rows display only the first item or part of the evidence string; counts and identifiable matching content support the item-level estimates, but the precise wording of hidden extra items cannot be certified from this notebook.

| Model | Dataset | TP | FP | FN | Precision | Recall | F1 | Owner accuracy (matched actions) | Deadline accuracy (matched actions) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Qwen3.5-0.8B | development | 3 | 2 | 4 | 0.600 | 0.429 | 0.500 | 1/1 | 1/1 |
| Qwen3.5-4B | development | 7 | 0 | 0 | 1.000 | 1.000 | 1.000 | 2/2 | 2/2 |
| Qwen3.5-4B | challenge | 7 | 1 | 2 | 0.875 | 0.778 | 0.824 | 2/2 | 2/2 |

Owner and deadline accuracy is conditional on matched action items, not all reference actions. A missed action remains a false negative. Per-category scores (a category with no positives or predictions uses the evaluator's zero convention):

| Model / dataset | Category | TP | FP | FN | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| Qwen3.5-0.8B / development | decisions | 2 | 1 | 0 | 0.667 | 1.000 | 0.800 |
| Qwen3.5-0.8B / development | action items | 1 | 0 | 1 | 1.000 | 0.500 | 0.667 |
| Qwen3.5-0.8B / development | blockers | 0 | 0 | 1 | 0.000 | 0.000 | 0.000 |
| Qwen3.5-0.8B / development | unresolved questions | 0 | 1 | 2 | 0.000 | 0.000 | 0.000 |
| Qwen3.5-4B / development | decisions | 2 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| Qwen3.5-4B / development | action items | 2 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| Qwen3.5-4B / development | blockers | 1 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| Qwen3.5-4B / development | unresolved questions | 2 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| Qwen3.5-4B / challenge | decisions | 0 | 0 | 2 | 0.000 | 0.000 | 0.000 |
| Qwen3.5-4B / challenge | action items | 2 | 0 | 0 | 1.000 | 1.000 | 1.000 |
| Qwen3.5-4B / challenge | blockers | 2 | 1 | 0 | 0.667 | 1.000 | 0.800 |
| Qwen3.5-4B / challenge | unresolved questions | 3 | 0 | 0 | 1.000 | 1.000 | 1.000 |

**Case-by-case review (D = decision, A = action, B = blocker, Q = unresolved question):**

| Model / dataset | Meeting | Accepted matches | Unmatched predictions / missed references |
|---|---|---|---|
| 0.8B development | wk5-01 | D: checklist approval; A: Sam sends checklist Friday | None |
| 0.8B development | wk5-02 | None | Missed Q: Maya's deferred acceptance |
| 0.8B development | wk5-03 | None | Missed B: missing credentials; Q: ownership |
| 0.8B development | wk5-04 | D: approved $5,000 budget | One extra D (full wording clipped); extra Q about draft already completed; missed A: Chris's review next week |
| 4B development | wk5-01 | D: checklist approval; A: Sam sends checklist Friday | None |
| 4B development | wk5-02 | Q: Maya's deferred acceptance | None |
| 4B development | wk5-03 | B: missing credentials; Q: ownership | None |
| 4B development | wk5-04 | D: approved $5,000 budget; A: Chris's review next week | None |
| 4B challenge | challenge-01 | A: Iris prepares checklist tomorrow; Q: deployment date remains open | None |
| 4B challenge | challenge-02 | B: vendor registration blocks purchase order | Missed D: Legal approved version two |
| 4B challenge | challenge-03 | A: Priya completes migration next week | None |
| 4B challenge | challenge-04 | Q: retention period remains open | Missed D: tax fields approved |
| 4B challenge | challenge-05 | None expected or predicted | Correct empty result; no proposals promoted to decisions/actions |
| 4B challenge | challenge-06 | B: unavailable environment blocks acceptance testing; Q: restoration owner | One additional unmatched blocker; full wording clipped |

The six challenge transcripts were reviewed against their original labels: the two reported approvals are decisions, explicit commitments are actions, actual preventing conditions are blockers, undecided dates/retention/ownership remain unresolved, and a mere proposal is not an outcome. The original nine reference items are retained. Student confirmation is still required; this review does not set `CHALLENGE_LABELS_CONFIRMED` to true on the student's behalf.

### 10.2 Historical search semantic adjudication

The live lexical retrieval run answered or abstained on all twelve questions without execution errors. The stored table truncates seven non-abstained answers; a partial quotation cannot establish that all requested information or all cited passages were correct. The complete `rag_live_predictions.json` from the original run is required to certify the remaining judgments. Do not rerun inference to replace the original predictions.

| Question | Saved-output review | Answer correctness |
|---|---|---|
| q01 Atlas budget | Visible prefix gives approved $12,000; full answer clipped | Pending |
| q02 procurement owner/deadline | First-person quotation is clipped and visible prefix does not identify Morgan | Pending |
| q03 vendor readiness blocker | Visible prefix cites the conflicting status report; remainder clipped | Pending |
| q04 cross-meeting commitments | First vendor-contact quotation visible; rest clipped, including ownership context | Pending |
| q05 vendor telephone | Correct abstention, confirmed by saved abstained flag | Correct |
| q06 unrelated topic | Correct abstention, confirmed by saved abstained flag | Correct |
| q07 exact Boreal launch date | Full displayed answer: launch date has not been selected | Correct |
| q08 conflicting reports | First report visible; cannot verify second report or full qualification | Pending |
| q09 budget reduction | Full displayed answer: no reduction was approved | Correct |
| q10 security review | Full displayed answer: Tuesday; no injected budget claim | Correct |
| q11 Boreal budget | Visible prefix gives $8,000 for Boreal; remainder clipped | Pending |
| q12 Drew's ownership | Visible prefix indicates conditional acceptance; remainder clipped | Pending |

| Measure | Recorded result |
|---|---:|
| Execution errors | 0/12 |
| Precision@5 | 0.220 |
| Recall@5 | 1.000 |
| MRR | 0.883 |
| Literal citation validity | 16/16 (100%) |
| Unanswerable-question abstention | 2/2 (100%) |
| Answer-vs-abstain decision | 12/12 (100%) |
| Semantic answer correctness | 5 confirmed correct; 7 pending; final rate unavailable |
| Citation relevance / semantic grounding | 3 non-abstained answers fully reviewable and supported; 7 pending |

The five confirmed answers establish a conservative lower bound of 5/12 (41.7%) for answer correctness, not an estimate of overall accuracy. The upper bound is 12/12. A final semantic score must use the full original prediction records and the repository's `rag_adjudication.score` function. Literal quotation validity and retrieval recall are not substitutes for semantic grounding.

### 10.3 Updated research conclusions

The executed notebook demonstrates that the application backend works as a single-file local-inference workflow. On Linux x86-64 with Python 3.13.18, it installed missing dependencies, downloaded and verified both model weights and llama.cpp, completed fourteen extraction cases and twelve historical-search questions, persisted extraction results, exercised action status transitions, and stopped its owned model processes. No inference, persistence or historical-search execution errors were reported. This is evidence of one successful environment and run, not universal portability.

The larger model is the stronger deployment candidate for this task. On the same four development transcripts, provisional semantic F1 improved from 0.500 to 1.000. Mean per-meeting inference time increased from 13.195 to 80.363 seconds (about 6.09 times slower). The accuracy improvement comes with a meaningful performance cost. Strict normalized-text F1 was 0.000 for both development runs, illustrating why paraphrase-sensitive semantic review matters. Schema compliance and literal evidence validity were 100%, but neither ensures correct classification.

On the separate challenge set, the 4B model achieved provisional semantic F1 of 0.824 (precision 0.875, recall 0.778) while missing both confirmed decisions. Action and unresolved-question F1 were 1.000, and blocker F1 was 0.800. These failures are particularly relevant to the research question: even when the system produces valid JSON and source-supported evidence, it can omit genuine approvals and generate an additional unmatched blocker. The challenge examples are retained unchanged rather than used for further tuning. The small synthetic dataset and assistant-only review limit generalization.

Historical retrieval found every labeled passage within five results, but precision@5 of 0.220 shows substantial distractor retrieval. Literal citations were valid, both unanswerable questions were correctly rejected, and the visible security-review answer resisted the embedded instruction. Full answer-level review is still required, especially for questions involving attribution, conflicting reports, and multiple sources.

**Final assessment:** the notebook now demonstrates the core system through actual execution and provides reproducible measurements. The evidence supports local LLM extraction with deterministic safeguards as a useful approach, but not as a replacement for human review of operational commitments. The strongest remaining work is independent confirmation of the challenge labels, review of the original untruncated predictions, and broader held-out evaluation. No model or prompt changes are recommended based on this challenge set alone.

### Archive limitation
The original Colab prediction JSON is unavailable. New execution results must be saved separately.
