# DSCI 598 research notebooks

**Student:** Michael Schemer, Maryville University.

The repository preserves the original research notebooks and adds local equivalents for Week 4.

| Notebook | Role |
|---|---|
| `DSCI598_Week3_Meeting_to_Action_Michael_Schemer.ipynb` | Original four-transcript dataset, manually annotated ground truth, schema validator and demonstration scorer (saved demonstration output, **not real LLM performance**) |
| `DSCI598_Milestone1_Qwen3.5_0.8B_Colab_Michael_Schemer.ipynb` | Original Colab execution notebook, with no fabricated model scores |
| `milestone1_local_baseline.ipynb` | Actual local llama.cpp 0.8B execution using the same Week 3 dataset and scoring methodology |
| `week4_model_comparison.ipynb` | Controlled 0.8B vs 4B local llama.cpp comparison, evaluating extraction F1, evidence validity, owner correctness on matched actions, and timing |

## Execute locally

Install both GGUF models via `bash scripts/setup_local_runtime.sh`, then install JupyterLab in the Python environment:

```bash
python -m pip install jupyterlab
python -m jupyter lab
```

Open the **local** notebooks above. Run the comparison from the repository root so it writes JSON into `results/model_comparison/`. These output files are ignored by Git to avoid accidental release of future private transcripts.

The comparison invokes one server at a time on port 8091 and uses fixed temperature 0 and the original strict evidence-span matching method. A successful health check in the desktop UI is not an evaluation of extraction accuracy.

**Caution:** Four simple synthetic meetings are a limited initial test. Interpret scores carefully and expand to a larger, frozen evaluation dataset before reporting project-wide reliability.
