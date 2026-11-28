# Local GGUF models — DSCI 598

The application uses local llama.cpp inference; the GGUF weights are **not** committed.

| Model file | Role |
|---|---|
| `Qwen3.5-4B-Q4_K_M.gguf` | Current Week 5 extraction and evaluation model |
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

Week 5 used Qwen3.5-4B on a **different four-meeting synthetic dataset** with seven reference items. Human-adjudicated semantic F1 was **0.750** initially, **0.833** after the first prompt revision, and **0.727** after a WK5-04-focused revision. The latest revision recovered WK5-04's approved budget and assigned review, but missed other expected blockers and questions. Prompt refinements are therefore **not yet accepted as reliably improved**.

See the [root README](../README.md), [Week 5 evaluation](../docs/week5.md), and [research notebooks](../notebooks/README.md). Do not commit model weights.
