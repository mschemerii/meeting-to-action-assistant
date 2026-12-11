# December 10 production-model benchmark — final evaluation

**Run:** `20261210T182621Z-2e3a24ca`  
**Archive SHA-256:** `2cf265ce95e6d6b81a744be159405ebd013ead55fdf0cad83da92639fa605cfe`  
**Review:** assistant-assisted, complete for all extraction items and 24 RAG answers; student confirmation remains pending. Original run outputs and frozen reference labels are unchanged.

## Extraction

| Dataset | TP | FP | FN | Precision | Recall | Semantic F1 | Strict F1 | Mean inference seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Development | 7 | 0 | 0 | 1.000 | 1.000 | 1.000 | 0.000 | 102.08 |
| Challenge | 7 | 1 | 2 | 0.875 | 0.778 | 0.824 | 0.235 | 69.64 |

The 4B model repeats the earlier challenge failures: the two reported approvals (contract version two and tax fields) are missed. The extra blocker is that nobody accepted the assignment to restore the environment; its quotation is valid but it is unmatched against the frozen labels. Owners and deadlines are correct for all four matched actions. No challenge examples were used for further tuning. The repeated challenge run is not a new blind holdout.

## Historical retrieval and answer generation

| Metric | Lexical cosine | BGE embeddings |
|---|---:|---:|
| Precision@5 (10 relevant questions) | 0.220 | 0.220 |
| Recall@5 | 1.000 | 1.000 |
| MRR | 0.883 | 0.900 |
| Answer correctness | 10/12 | 12/12 |
| Citation relevance (all excerpts, non-abstentions) | 8/10 | 8/10 |
| Evidence grounding (non-abstentions) | 10/10 | 10/10 |
| Exact citation offsets | 16/16 | 18/18 |
| Correct abstention on unanswerable questions | 2/2 | 2/2 |

Lexical q02 and q04 omit the responsible individuals’ names. BGE includes both owners and deadlines, but includes off-topic budget, schedule and validation excerpts on q04. Both modes retrieve and cite additional information from outside the specified vendor-readiness meeting on q03. These are relevance failures, not fabricated evidence. On the small fixed dataset, BGE improves completeness by 16.7 percentage points and MRR by 0.017, without improving precision@5 or citation relevance. The same Qwen 4B generation model is used in both modes, so this is a comparison of end-to-end retrieval configurations, not proof that embeddings alone caused the difference. Both modes correctly abstain on two unanswerable questions and ignore the embedded injection example.

## Reproducibility and limitations

The original archive, individual JSON files and their checksums are preserved at the run root. Completed post-run judgments and metrics are kept separately under `adjudicated/`, with prediction digests binding the reviews to the original outputs. The repository’s exact scoring functions were used. This successful Linux/Python 3.13.18 run used llama.cpp build 12977 and the specified Qwen and BGE GGUF files. All 34 inference experiments completed without recorded inference or persistence errors. Results are from small synthetic datasets, a repeat challenge run, one execution environment and an assistant-assisted semantic review. Independent student confirmation, inter-rater agreement and broader real-meeting evaluation remain limitations. No further model tuning or inference was performed.
