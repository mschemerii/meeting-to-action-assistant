# Local GGUF models — DSCI 598

Place these downloaded, Git-ignored GGUF files in `models/`:

- `Qwen3.5-4B-Q4_K_M.gguf` — **primary Week 5 extraction candidate**.
- `Qwen3.5-0.8B-UD-Q4_K_XL.gguf` — lightweight research baseline.

Run `bash scripts/setup_local_runtime.sh` to set up missing models/runtime or `bash scripts/migrate_local_assets.sh` to copy existing local assets without overwriting them. Model downloads and inference happen on your Mac; weights must not be committed.

## Selecting the configured model

In the PySide6 **Configuration** screen, choose the GGUF file and the project-local `llama-server` executable, then **Save Configuration**. Launch with `bash scripts/start_app.sh` from the repository root. The app starts the selected local model on localhost port **8080**, checks readiness and exposes the LLM response test. Restart the app after changing the selected GGUF.

A successful response test checks connectivity, **not** extraction correctness.

## Baseline comparison

The Week 4 four-transcript local comparison produced valid structured output on 4/4 meetings for both models. Under strict exact-evidence scoring, the 0.8B decision/action F1 scores were **0.286/0.000** and the 4B scores were **0.333/0.000**. The 4B model nonetheless identified the six intended decisions/actions with correct owners; overly broad supporting quotation spans prevented most exact matches. These small-sample metrics should not be used as general performance claims.

Week 5 will evaluate the primary 4B model using item-level correctness, evidence integrity and owner attribution in addition to exact-span matching. See [research notebooks](../notebooks/README.md).
