"""Semantic review scoring must be explicit and fail closed."""
import importlib.util
from pathlib import Path
import pytest

spec = importlib.util.spec_from_file_location("adjudicate_week6", Path(__file__).resolve().parents[1] / "scripts/adjudicate_week6.py")
review = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review)


def test_semantic_scores_and_abstention():
    dataset = {"questions": [{"id":"a","type":"answerable"},{"id":"b","type":"unanswerable"},{"id":"c","type":"answerable"}]}
    predictions = [
        {"mode":"lexical","id":"a","answer":"quote","abstained":False,"excerpts":[{"quote":"quote"}]},
        {"mode":"lexical","id":"b","answer":"No evidence","abstained":True,"excerpts":[]},
        {"mode":"lexical","id":"c","error":"connection refused"}]
    judgments = [{"mode":"lexical","id":p["id"],"answer_correct":True,"citations_relevant":True,"evidence_grounded":True} for p in predictions]
    result = review.score(dataset, predictions, judgments)["lexical"]
    assert result["answer_correct"]["rate"] == 2/3
    assert result["citations_relevant"]["rate"] == 1/2
    assert result["evidence_grounded"]["rate"] == 1/2
    assert result["abstention_correct"]["rate"] == 2/3
    assert result["errors"] == 1
    with pytest.raises(ValueError, match="exactly once"):
        review.score(dataset, predictions, judgments[:-1])
    judgments[0]["answer_correct"] = None
    with pytest.raises(ValueError, match="boolean"):
        review.score(dataset, predictions, judgments)


def test_retrieval_only_is_not_semantic_result():
    with pytest.raises(ValueError, match="Retrieval-only"):
        review.score({"questions":[{"id":"a","type":"answerable"}]},
                     [{"mode":"lexical","id":"a","sources":[]}], [])
