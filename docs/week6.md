# Week 6 — historical search (candidate)

Stacked on the Week 5 extraction candidate. No merge or live-model acceptance is implied.

Search History accepts a question, synchronizes deterministic overlapping transcript passages to SQLite, ranks them locally, and asks the configured chat model to select relevant literal excerpts. Each displayed excerpt is checked against its cited passage. The UI displays meeting title, ID, and original character offsets. Empty retrieval or an empty model selection produces an insufficient-evidence response. Invalid citations fail closed.

Default retrieval is lexical cosine. For optional dense retrieval, start a separate localhost OpenAI-compatible embedding server with an embedding-capable model (not the chat model), and enter its /v1 URL in Search History. The first advertised embedding model is used. Embeddings are calculated in memory per search, not cached; the existing chunk_embeddings table is reserved for later optimization. No cloud endpoint or automatic model download. A failing embedding endpoint is reported, not silently replaced by lexical retrieval.

This initial RAG implementation is extractive: it displays validated quotes instead of unconstrained generated summaries. Literal validity is not proof of relevance or completeness. Dense retrieval scores are not calibrated confidence. It indexes imported transcripts regardless of extraction status, including old meetings. Search is over the current local database; no cross-user or external storage. Large archives may be slow; the current prototype ranks all chunks.

## Acceptance

Run python -m pytest -q on the feature branch, then run python scripts/run_week5_evaluation.py with the local 4B chat model. Independently adjudicate all four cases; target semantic F1 >= 0.8333 with valid evidence and report regressions. Do not reuse historical adjudication on new predictions.

Launch the GUI, import multiple synthetic transcripts, search a known decision, an action owner, and an absent topic. Confirm each quote and offset against the original transcript; repeat with a local embedding endpoint. Restart and check the existing database remains intact. No local Mac inference or GUI acceptance is established by this commit.
