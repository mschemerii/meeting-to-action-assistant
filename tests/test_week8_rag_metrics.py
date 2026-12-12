"""RAG aggregation must not silently lose question results."""
import importlib.util
from pathlib import Path
import pytest

spec=importlib.util.spec_from_file_location("week8_eval",Path(__file__).resolve().parents[1]/"scripts"/"run_week8_evaluation.py")
runner=importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def test_legacy_backend_names_aggregate():
    rows=[{"id":"a","mode":"lexical cosine","recall_at_k":.5,"citation_checks":[True]},
          {"id":"b","mode":"lexical cosine","recall_at_k":1,"citation_checks":[True,False]},
          {"id":"a","mode":"local embeddings","recall_at_k":1,"citation_checks":[True]}]
    result=runner.summarize_rag(rows,["lexical","dense"])
    assert result["lexical"]["questions"]==2
    assert result["lexical"]["recall_at_k"]["mean"]==.75
    assert result["lexical"]["citations_valid"]==2
    assert result["lexical"]["citations_total"]==3
    assert result["dense"]["questions"]==1


def test_requested_mode_preserves_error_records():
    rows=[{"id":"a","requested_mode":"dense","mode":"dense","error":"offline"},
          {"id":"b","requested_mode":"dense","mode":"local embeddings","abstained":True,
           "recall_at_k":0,"retrieval_seconds":.2}]
    result=runner.summarize_rag(rows,["dense"])["dense"]
    assert result["questions"]==2 and result["errors"]==1
    assert result["abstentions"]==1
    assert result["recall_at_k"]["n"]==1


@pytest.mark.parametrize("rows", [[],[{"id":"a","mode":"unknown"}],
    [{"id":"a","mode":"lexical cosine"},{"id":"a","mode":"lexical"}]])
def test_invalid_aggregation_fails_loudly(rows):
    with pytest.raises(ValueError):
        runner.summarize_rag(rows,["lexical"])
