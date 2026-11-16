# DSCI 598 research notebooks

**Michael Schemer — Maryville University**

The repository preserves the Week 3 research artifacts and provides local Week 4 experiments:

| Notebook | Purpose |
|---|---|
| `DSCI598_Week3_Meeting_to_Action_Michael_Schemer.ipynb` | Four synthetic transcripts, manually labeled reference items, schema validation and demonstration scoring; demonstration metrics are not actual inference results |
| `DSCI598_Milestone1_Qwen3.5_0.8B_Colab_Michael_Schemer.ipynb` | Earlier Colab experiment setup; do not assume it reports validated local inference |
| `milestone1_local_baseline.ipynb` | Local llama.cpp 0.8B baseline on the Week 3 examples |
| `week4_model_comparison.ipynb` | Actual sequential local comparison of 0.8B and 4B on frozen reference items |

## Running locally

With the project's virtual environment active, run:

```bash
python -m pip install jupyterlab
python -m jupyter lab
```

Open `notebooks/week4_model_comparison.ipynb`. Jupyter may set the kernel's working directory to `notebooks/`, even when launched from the repository root. Resolve the repository root before resolving `models/`, `runtime/`, and `results/`. The output belongs in `<repository>/results/model_comparison/week4_model_comparison.json`, not `notebooks/results/`. Those generated files are ignored by Git.

Jupyter execution can dirty tracked notebooks by saving cell outputs/metadata. Preserve an executed copy in `results/` before restoring the tracked notebook; avoid destroying code edits.

## Actual Week 4 observations

The actual local run contains four transcripts with **three reference decisions and three reference actions**. The two models each produced **4/4 valid structured extraction responses**.

| Metric (strict exact-span scoring) | 0.8B | 4B |
|---|---:|---:|
| Decision F1 | 0.286 | 0.333 |
| Action F1 | 0.000 | 0.000 |
| Overall F1 | 0.200 | 0.167 |
| Total inference time | 1.61 s | 3.52 s |

**Important:** Evidence matching requires an exact match between the full predicted quotation and the human reference span. The 4B model extracted all six intended items with sensible classifications and owners, and correctly left the unresolved meeting empty. But several quotations contained speaker names or surrounding clauses, so the scorer counted them as false positives and reference spans as false negatives. The 0.8B model omitted all action items and included a proposed, unconfirmed decision. Preserve the original strict-scoring figures as experimental results; do not misinterpret them as semantic extraction accuracy.

## Week 5 evaluation work (planned)

Keep the frozen Week 4 comparison unchanged as a reproducible baseline. Build a separately labeled, expanded test set with ambiguous proposals, accepted actions, unassigned requests, blockers and unresolved questions. Measure item-level precision/recall/F1, evidence validity, owner attribution and schema compliance **separately** from literal evidence-span agreement. Run actual local inference and report results honestly; do not invent model scores.

The four synthetic examples are insufficient to claim real-world reliability.
