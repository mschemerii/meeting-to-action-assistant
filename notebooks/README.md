# DSCI 598 research notebooks

**Michael Schemer — Maryville University**

## Final project submission

**[Meeting-to-Action Assistant — Final Capstone Notebook](Meeting_to_Action_Assistant_Final_Capstone.ipynb)**

This is the primary submission notebook for the DSCI 598 capstone project, due December 13, 2026. It consolidates the summary report, dataset analysis, model comparison and selection, extraction implementation, evaluation, historical search/RAG analysis, technical challenges, and conclusions into one notebook. The saved inference outputs correspond to the latest December 11 run. The [December 11 review](../benchmarks/20261211T104559Z-1b5f0b4d/review.md) is separate from the preserved December 10 archive; student confirmation remains pending. The original December 11 ZIP is not yet archived.

## Supporting research notebooks

The notebooks below preserve early experiments and provide supporting historical context; they are not the primary submission. Week 5's executable ingestion and extraction pipeline is in the Python package, with evaluation fixtures under `data/` and a command-line benchmark runner.

| Notebook | Purpose |
|---|---|
| `DSCI598_Week3_Meeting_to_Action_Michael_Schemer.ipynb` | Four synthetic transcripts, reference labels, schema checks, and demonstration scoring (not verified local model results) |
| `DSCI598_Milestone1_Qwen3.5_0.8B_Colab_Michael_Schemer.ipynb` | Earlier Colab experiment setup; no saved execution outputs |
| `milestone1_local_baseline.ipynb` | Runnable local llama.cpp 0.8B baseline protocol; no saved execution outputs |
| `week4_model_comparison.ipynb` | Actual sequential local comparison of 0.8B and 4B with frozen reference items |

## Running notebooks locally

```bash
python -m pip install jupyterlab
python -m jupyter lab
```

When Jupyter sets the working directory to `notebooks/`, resolve repository-local `models/`, `runtime/`, and `results/` from the repository root. Save executed copies under ignored `results/` if tracked notebook outputs or metadata change.

## Historical Week 4 results

Both models returned **4/4 valid structured responses** on the original four synthetic transcripts.

| Metric (strict exact-evidence matching) | 0.8B | 4B |
|---|---:|---:|
| Decision F1 | 0.286 | 0.333 |
| Action F1 | 0.000 | 0.000 |
| Overall F1 | 0.200 | 0.167 |
| Aggregate inference time | 1.61 s | 3.52 s |

The 4B outputs contained the intended decision/action content with sensible owners, but differences in quotation boundaries lowered strict scores. Retain this historic policy and its results instead of relabeling them as semantic accuracy.

## Week 5 evaluation (implemented outside notebooks)

Week 5 now imports TXT/DOCX/text PDF, extracts with local Qwen3.5-4B, verifies evidence, and stores results in SQLite. The four-meeting synthetic fixture is `data/week5_labeled_examples.json`, with **seven reference items**. Human-reviewed semantic item-level scores are tracked separately from automatically normalized text matching.

| Qwen3.5-4B prompt version | Semantic TP | FP | FN | F1 |
|---|---:|---:|---:|---:|
| Initial Week 5 | 6 | 3 | 1 | **0.750** |
| First classification refinement | 5 | 0 | 2 | **0.833** |
| WK5-04-focused refinement | 4 | 0 | 3 | **0.727** |

WK5-04's budget approval and Chris's next-week review were recovered in that run; WK5-02's open request and WK5-03's blocker/open ownership question were omitted. The non-monotonic result means that intermediate prompt was not accepted. Later deterministic corrections achieved semantic F1 1.000 on the reused development set, as documented in the root README.

Run the current experiment from the repository root with a local 4B server:

```bash
python scripts/run_week5_evaluation.py
```

Each invocation creates an ignored, uniquely named results directory. The initial model predictions and manual mapping are retained at `data/week5_baseline_predictions.json` and `data/week5_baseline_adjudication.json`. New predictions require **new** independent human adjudication before reporting semantic F1.

The same four synthetic meetings were used repeatedly for prompt iterations; they are not an independent held-out test set. Results cannot establish production reliability or broad generalization. See [Week 5 evaluation notes](../docs/week5.md).

Week 7 focused on desktop implementation. Week 8 completed the final notebook benchmark; see the [review report](../benchmarks/20261210T182621Z-2e3a24ca/adjudicated/final_review.md).
