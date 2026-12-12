# Local GGUF models — DSCI 598

The application uses local llama.cpp inference; the GGUF weights are **not** committed.

| Model file | Role |
|---|---|
| `Qwen3.5-4B-Q4_K_M.gguf` | Final extraction and answer-generation model |
| `bge-small-en-v1.5-q8_0.gguf` | Final semantic retrieval embedding model |
| `Qwen3.5-0.8B-UD-Q4_K_XL.gguf` | Smaller Week 4 research baseline |

Install missing assets with `bash scripts/setup_local_runtime.sh` or copy existing files without overwriting them using `bash scripts/migrate_local_assets.sh`.

## Model configuration and availability

In the PySide6 **Configuration** screen select the GGUF and project-local `llama-server` executable, then **Save Configuration**. Launch with:

```bash
bash scripts/start_app.sh
```

The managed server uses `127.0.0.1:8080` by default. Restart the app after changing the model. The saved **model ID** must match the identifier returned by the local server:

```bash
curl -s http://127.0.0.1:8080/v1/models
python -c "from meeting_to_action.configuration import llm_model; print(repr(llm_model()))"
```

A model can pass a connectivity/health check and still misclassify decisions or commitments. The Week 5 parser accepts a single fenced JSON response, then applies strict schema and evidence validation; evidence validity alone cannot prove that a claim is semantically correct.

## Evaluation history

The Week 4 comparison produced four valid structured responses for each model. Under the original **strict exact-evidence** policy, 0.8B decision/action F1 was **0.286/0.000**; 4B was **0.333/0.000**. The historical scores reflect span-boundary mismatches, not independently adjudicated semantic accuracy.

Week 5 used Qwen3.5-4B on a **different four-meeting synthetic dataset** with seven reference items. Human-adjudicated semantic F1 was **0.750** initially, **0.833** after the first prompt revision, and **0.727** after a WK5-04-focused revision. That revision recovered WK5-04's approved budget and assigned review, but missed other expected blockers and questions. Later deterministic corrections achieved student-confirmed semantic F1 1.000 on the same four development transcripts; the December 10 repeat challenge evaluation achieved assistant-reviewed semantic F1 0.824, pending student confirmation.

See the [root README](../README.md), [Week 5 evaluation](../docs/week5.md), and [research notebooks](../notebooks/README.md). Do not commit model weights.

Week 7 automatically loads the configured model, displays progress, and manages local shutdown. No model change or new accuracy claim was made during Week 7. The subsequent final notebook validated both production models; see [final benchmark](../benchmarks/20261210T182621Z-2e3a24ca/adjudicated/final_review.md). See [Week 7](../docs/week7.md).

The latest December 11 repeat reproduced the December 10 semantic scores; see [latest evaluation](../benchmarks/20261211T104559Z-1b5f0b4d/review.md).

December 12 repeated the reviewed prediction results; see [latest review](../benchmarks/20261212T142341Z-3e0e882b/review.md).
