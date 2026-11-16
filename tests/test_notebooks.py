"""Ensure the locally executable research notebooks are valid and have no invented outputs."""
import ast
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LOCAL_NOTEBOOKS = [
    "notebooks/milestone1_local_baseline.ipynb",
    "notebooks/week4_model_comparison.ipynb",
]

@pytest.mark.parametrize("relative", LOCAL_NOTEBOOKS)
def test_notebook_code_is_syntactically_valid(relative):
    book = json.loads((ROOT / relative).read_text(encoding="utf-8"))
    assert book["nbformat"] == 4
    assert len(book["cells"]) >= 10
    for cell in book["cells"]:
        if cell["cell_type"] == "code":
            source = "".join(cell["source"])
            ast.parse(source)
            assert cell.get("execution_count") is None
            assert not cell.get("outputs")

def test_week4_comparison_is_two_model_design():
    content = (ROOT / LOCAL_NOTEBOOKS[1]).read_text(encoding="utf-8")
    assert "Qwen3.5-0.8B-UD-Q4_K_XL.gguf" in content
    assert "Qwen3.5-4B-Q4_K_M.gguf" in content
    assert "score_items" in content
    assert "owner" in content
