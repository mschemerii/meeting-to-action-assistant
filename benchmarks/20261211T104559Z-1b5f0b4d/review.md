# December 11 final execution and semantic review

**Run:** `20261211T104559Z-1b5f0b4d`  
**Source:** [Executed notebook at immutable revision](https://github.com/mschemerii/meeting-to-action-assistant/blob/c9e6410b73465c269097d5771cc41c912b44e644/notebooks/Meeting_to_Action_Assistant_Final_Capstone.ipynb)  
**Review:** assistant-assisted; student confirmed the semantic judgments and frozen challenge labels on December 12, 2026. The full extraction reference/prediction lists and all 24 answers and citation excerpts are recovered from the saved notebook displays. These records are not the original benchmark ZIP. The December 10 archive remains unchanged.

| Metric | December 10 | December 11 |
|---|---:|---:|
| Development semantic F1 | 1.000 | 1.000 |
| Challenge semantic F1 | 0.824 | 0.824 |
| Development mean inference seconds | 102.080 | 53.145 |
| Challenge mean inference seconds | 69.639 | 37.833 |
| Lexical answer correctness | 10/12 | 10/12 |
| BGE answer correctness | 12/12 | 12/12 |
| Lexical MRR | 0.883 | 0.883 |
| BGE MRR | 0.900 | 0.900 |
| Precision@5 (both modes) | 0.220 | 0.220 |
| Recall@5 (both modes) | 1.000 | 1.000 |
| Citation relevance (both modes) | 8/10 | 8/10 |
| Valid citation offsets (automated) | 34/34 | 34/34 |

The December 11 extraction review identifies 7 TP, 0 FP, 0 FN on development and 7 TP, 1 FP, 2 FN on challenge. Both missed approvals and the extra unassigned-restoration blocker recur. All four matched actions have correct owners and deadlines. Lexical q02 and q04 omit speaker names; both methods include out-of-scope evidence on q03 and irrelevant evidence on q04. BGE answers all 12 questions correctly under the completeness policy, not a claim of perfect citation relevance or broader generalization. Both methods correctly abstain on two unanswerable questions.

The December 11 notebook records zero inference or persistence errors and successful shutdown. The original first extraction cell executed both splits, then the separate challenge cell executed the six challenge cases again; the latter predictions feed the saved metrics. Consequently the 10 extraction cases and 24 RAG combinations describe the reported evaluation, not the total number of inference attempts. Both executions are retained. Latency differences are descriptive only; runtime conditions were not controlled.

The December 11 original export ZIP was supplied in conversation but has not yet been committed to this repository, so original artifact checksums and retrieval candidates cannot be independently verified. Automated citation validity is reported as saved, not re-created. The December 10 original archive is fully preserved as a separate historical comparison. The repeated challenge is not a new blind holdout, and the small synthetic data and assistant-assisted review limit generalization.
