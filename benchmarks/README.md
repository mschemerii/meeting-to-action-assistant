# Benchmark records

Reference datasets are versioned in [data](../data/README.md). The final notebook embeds those fixtures to support standalone execution.

## Historical results

- [December 9, 2026 metrics](20261209T212431Z-fd554618/metrics.json) and [review](20261209T212431Z-fd554618/semantic_review.md): preserved from the previous notebook execution, with provisional semantic extraction scores and incomplete RAG adjudication. The original raw RAG predictions are unavailable.
- Earlier Week 5 prediction, adjudication and correction records: [week5_baseline_adjudication.json](../data/week5_baseline_adjudication.json), [week5_baseline_predictions.json](../data/week5_baseline_predictions.json), [week5_final_adjudication.json](../data/week5_final_adjudication.json), [week5_final_correction_audit.json](../data/week5_final_correction_audit.json), [week5_final_predictions.json](../data/week5_final_predictions.json). These remain in their original locations to avoid breaking existing scripts.

## New production-model run

After the current notebook finishes, download its generated `<run-id>_benchmark_artifacts.zip`. Review the archive for private information, extract the synthetic benchmark JSON files into `benchmarks/<run-id>/`, and commit them together. Keep the original predictions, traces, environment manifest, review templates and checksums. Do not commit model weights, databases, private transcripts or logs. Preserve each run separately; never overwrite an earlier experiment.

The new Qwen 4B + BGE run has not yet been received; no new results are claimed here.
