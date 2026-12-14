# Benchmark records

Reference datasets are versioned in [data](../data/README.md). The final notebook embeds those fixtures to support standalone execution.

## Historical results

- [December 9, 2026 metrics](20261209T212431Z-fd554618/metrics.json) and [review](20261209T212431Z-fd554618/semantic_review.md): preserved from the previous notebook execution, with provisional semantic extraction scores and incomplete RAG adjudication. The original raw RAG predictions are unavailable.
- Earlier Week 5 prediction, adjudication and correction records: [week5_baseline_adjudication.json](../data/week5_baseline_adjudication.json), [week5_baseline_predictions.json](../data/week5_baseline_predictions.json), [week5_final_adjudication.json](../data/week5_final_adjudication.json), [week5_final_correction_audit.json](../data/week5_final_correction_audit.json), [week5_final_predictions.json](../data/week5_final_predictions.json). These remain in their original locations to avoid breaking existing scripts.

## New production-model run

For future runs, after the notebook finishes, download its generated `<run-id>_benchmark_artifacts.zip`. Review the archive for private information, extract the synthetic benchmark JSON files into `benchmarks/<run-id>/`, and commit them together. Keep the original predictions, traces, environment manifest, review templates and checksums. Do not commit model weights, databases, private transcripts or logs. Preserve each run separately; never overwrite an earlier experiment.

## December 10 final production-model benchmark

- [Run directory](20261210T182621Z-2e3a24ca/): original prediction files, reference fixtures, environment, metrics, traces, review templates and checksum manifest.
- [Final evaluation](20261210T182621Z-2e3a24ca/adjudicated/final_review.md) and [machine-readable metrics](20261210T182621Z-2e3a24ca/adjudicated/final_metrics.json): complete post-run semantic review, with student confirmation pending.
- [Original benchmark archive](20261210T182621Z-2e3a24ca/original_benchmark_artifacts.zip): unchanged upload.

The Qwen 4B + BGE run completed 10 extraction cases and 24 RAG cases with no recorded inference or persistence errors. The original automated outputs and subsequent semantic judgments are kept separate. No further inference or tuning was performed.

## December 11 submission benchmark

[Notebook-derived evidence and semantic review](20261211T104559Z-1b5f0b4d/review.md) · [Metrics](20261211T104559Z-1b5f0b4d/metrics.json) · [Extraction judgments](20261211T104559Z-1b5f0b4d/extraction_review.json) · [RAG judgments](20261211T104559Z-1b5f0b4d/rag_review.json). [Original December 11 ZIP](20261211T104559Z-1b5f0b4d/original_benchmark_artifacts.zip) · [Student confirmation](20261211T104559Z-1b5f0b4d/student_confirmation.json). All 18 entries in the checksum manifest passed verification. The ZIP preserves the automated run before semantic review.

Archive SHA-256 `51bf6bfe5881e75ca0c24b47aa03f7e801fb392f924065d61c56c61bf9400a73`.

## December 12 latest execution

[Notebook-derived review](20261212T142341Z-3e0e882b/review.md) and [metrics](20261212T142341Z-3e0e882b/metrics.json). The [final capstone notebook](../notebooks/Meeting_to_Action_Assistant_Final_Capstone.ipynb) records the export of `20261212T142341Z-3e0e882b_benchmark_artifacts.zip` (22,991 bytes). The original ZIP is still pending.
