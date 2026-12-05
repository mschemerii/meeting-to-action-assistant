# Week 6 — historical search and RAG

Week 5 was accepted and merged in PR #5. Week 6 remains a draft in PR #4 against main.

## Implementation

Search History synchronizes overlapping 1,200-character passages (180-character overlap, newline boundary preferred), ranks them using lexical cosine or optional local embeddings, and asks the configured chat model to select exact quotations. Quotation and citation IDs are checked against retrieved passages. The UI presents sources and permits opening the original transcript with the passage highlighted. Empty retrieval or an empty selection abstains. Invalid citations fail closed. Contradictory passages are requested explicitly, but relevance and completeness still require evaluation.

Document embeddings use the existing SQLite chunk_embeddings table, keyed by endpoint, advertised model, dimensions and preprocessing version. Query vectors are computed per search. New or changed chunks are embedded on demand, and deleted/replaced chunks cascade to their cached vectors. No schema migration, cloud inference, or external vector database. The first advertised model is used unless a model ID is entered. If weights change under an identical endpoint/model alias and dimension, use a new alias or clear that model's cache; the application cannot verify remote model weight identity. Retrieval still scans all chunks, and indexing synchronizes all meeting records on search. It is not a large-scale ANN implementation.

## Local setup

Use the existing chat model on localhost port 8080. For dense retrieval, obtain an embedding-capable GGUF locally (a candidate is the compact BGE-small-en-v1.5 model; suitability and runtime compatibility must be tested). Start a second llama-server on port 8081 with embedding mode, mean pooling if appropriate for the selected model, and a unique model alias. Inspect the installed binary's --help for supported arguments. Example, substituting actual paths:

```bash
/path/to/llama-server -m /path/to/embedding-model.gguf --host 127.0.0.1 --port 8081 --embedding --pooling mean --alias local-embed-v1
curl http://127.0.0.1:8081/v1/models
```

In Search History use http://127.0.0.1:8081/v1 and local-embed-v1. Leave both fields blank for lexical retrieval. An unavailable endpoint is an error, not a silent fallback.

## Evaluation

The separate synthetic fixture data/week6_rag_examples.json has six meetings and twelve questions with explicit relevant quotations and expected answer meaning. Labels require student review. It is a development benchmark, not a held-out generalization estimate. The evaluation runner creates a temporary SQLite database; it never touches the application's database.

```bash
python -m pytest -q
python scripts/run_week6_evaluation.py --retrieval-only
python scripts/run_week6_evaluation.py
python scripts/run_week6_evaluation.py --embedding-url http://127.0.0.1:8081/v1 --embedding-model local-embed-v1
```

The last command compares both retrieval methods using the same questions. Each run creates an independent results/week6 directory with predictions, metrics and arguments. Precision@K counts relevant returned passages divided by K (missing results count against precision); recall@K counts unique labeled spans covered divided by labeled spans; MRR uses the first relevant passage. Questions without labeled passages are excluded from ranking metrics. Literal citation validity checks original transcript offsets. It does not measure semantic grounding. Errors and metric coverage are reported; no failed case should be excluded when claiming an end-to-end pass. Timing includes indexing, cache work and model lookup; first dense query is cold and later queries warm, not a controlled latency comparison.

Review each returned answer against expected meaning, including contradictory evidence and correct abstention. Human-reviewed correctness, citation relevance, grounding and abstention scores remain pending until actual predictions exist. A quote may be literal yet misleading or irrelevant.

## Acceptance

Run tests locally and repeat Week 5 regression benchmark if extraction changes (none are intended). Test lexical and dense search in the GUI on multiple synthetic meetings; open source passages, verify offsets, test absent topics, restart and confirm cached embeddings and existing records persist. Validate error behavior when either local server is unavailable. Do not merge PR #4 until student acceptance and actual evaluation results are documented.

## December 5 closeout review

GitHub Actions Python checks succeeded for revision 1801272 (run 46834256738). An independent deterministic cross-check of the repository fixture and lexical cosine algorithm found all labeled spans within the first five results: Precision@5 = 0.22, Recall@5 = 1.00, MRR = 0.8833 across ten questions with relevant spans. The two unanswerable questions are excluded from these ranking metrics. This cross-check reimplemented the published scoring logic over the six short single-chunk transcripts; it was not a run of the Python application, SQLite, or live local LLM. All labeled quotations were found in the fixture. The q03 and q11 reference passages ranked second and third respectively; distractors remain. No live latency or dense retrieval measurements are claimed.

For each live evaluation run, create an explicit review template, inspect predictions and fill in the boolean fields before scoring:

```bash
python scripts/adjudicate_week6.py results/week6/run_DIRECTORY --template
# Edit semantic_adjudication.json in that run directory.
python scripts/adjudicate_week6.py results/week6/run_DIRECTORY
```

Answer accuracy and abstention accuracy use all questions; citation relevance and semantic grounding are question-level measures over non-abstained responses, with errors counted as failures. Correct abstentions do not contribute a citation denominator. Blank, partial, duplicate, or retrieval-only adjudications are rejected. Actual local inference, dense comparison and macOS desktop acceptance remain pending. The new scoring tests are not evidence of live-model performance.
