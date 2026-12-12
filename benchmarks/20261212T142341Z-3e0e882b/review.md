# December 12 execution — latest submission evidence

Run: `20261212T142341Z-3e0e882b`. [Immutable executed notebook](https://github.com/mschemerii/meeting-to-action-assistant/blob/07ef339666061fb6d6293dffa4d1c8da12aa007e/notebooks/Meeting_to_Action_Assistant_Final_Capstone.ipynb).

The saved output records 10 extraction cases and 24 RAG question/method combinations, zero inference or persistence errors, and zero remaining owned servers. The challenge was executed twice; the reported metrics use the second challenge execution.

All 40 reference/prediction category rows exactly match the December 11 evaluation. All 24 RAG answers and their citation quotations, citation numbers and offsets match December 11 after excluding regenerated meeting UUIDs. The same explicit semantic judgments therefore apply to these displayed predictions; this is an assistant-assisted repeat review, not a new independent human rating. Michael Schemer confirmed the December 11 judgments and frozen challenge labels on December 12; the latest execution has not been separately student-attested.

| Measure | Dec. 10 | Dec. 11 | Dec. 12 |
|---|---:|---:|---:|
| Development semantic F1 | 1.000 | 1.000 | 1.000 |
| Challenge semantic F1 | 0.824 | 0.824 | 0.824 |
| Lexical answer correctness | 10/12 | 10/12 | 10/12 |
| BGE answer correctness | 12/12 | 12/12 | 12/12 |
| Development mean inference seconds | 102.080 | 53.145 | 92.372 |
| Challenge mean inference seconds | 69.639 | 37.833 | 61.631 |
| Precision@5 (both modes) | 0.220 | 0.220 | 0.220 |
| Recall@5 (both modes) | 1.000 | 1.000 | 1.000 |
| Lexical / BGE MRR | 0.883 / 0.900 | 0.883 / 0.900 | 0.883 / 0.900 |
| Citation relevance (both modes) | 8/10 | 8/10 | 8/10 |
| Automated valid citation offsets | 34/34 | 34/34 | 34/34 |

Development: 7 TP, 0 FP, 0 FN. Challenge: 7 TP, 1 FP, 2 FN. The same two reported approvals are missed, and the same unassigned-restoration blocker is unmatched. All four matched action owners and deadlines are correct. Lexical q02 and q04 omit names; both retrieval methods include irrelevant evidence on q03 and q04. Both abstain correctly on two unanswerable questions. BGE improves answer completeness but not precision or citation relevance.

The repeated outputs support repeatability on the fixed synthetic cases, not generalization to unseen real meetings. Runtime conditions were not controlled. The original December 12 ZIP and raw traces have not been supplied; the archived files here are notebook-derived evidence, not the raw export. The December 11 original ZIP was supplied in conversation but is not yet in GitHub. No runtime outputs or reference labels were changed. Runtime review flags represent the state at execution, before post-run adjudication.
