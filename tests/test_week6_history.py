import json
from types import SimpleNamespace
import pytest
from meeting_to_action import history
from meeting_to_action.storage import initialize_database, import_meeting


def database(tmp_path):
    path = initialize_database(tmp_path / "history.sqlite")
    for name, content in [("budget.txt", "Lee: Finance approved $5000 for the budget."), ("vendor.txt", "Nina: Validation requires vendor credentials.")]:
        import_meeting(path, SimpleNamespace(source_filename=name, source_type="txt", transcript_text=content))
    return path


def test_index_offsets_and_idempotence(tmp_path):
    path = database(tmp_path)
    first = history.index_history(path)
    assert len(first) == 2
    assert first == history.index_history(path)
    text = "abc " * 1000
    parts = list(history.chunks(text))
    assert parts[0][0] == 0 and parts[-1][1] == len(text)
    assert all(text[a:b] == c for a,b,c in parts)
    assert all(a <= previous[1] for previous, (a,b,c) in zip(parts, parts[1:]))


def test_lexical_retrieval_and_no_match(tmp_path):
    path = database(tmp_path)
    mode, hits = history.retrieve(path, "Who approved the budget?")
    assert mode == "lexical cosine"
    assert hits[0]["title"] == "budget.txt"
    assert history.retrieve(path, "zebra")[1] == []


def test_local_embeddings(tmp_path, monkeypatch):
    path = database(tmp_path)
    def request(url, data=None, timeout=30):
        if url.endswith("/models"):
            return {"data":[{"id":"embedding"}]}
        return {"data":[{"index":i,"embedding":[1,0] if "budget" in t.lower() else [0,1]} for i,t in enumerate(data["input"])]}
    monkeypatch.setattr(history, "_json_request", request)
    mode, hits = history.retrieve(path, "budget", embedding_url="http://127.0.0.1:8081/v1")
    assert mode == "local embeddings"
    assert hits[0]["title"] == "budget.txt"


@pytest.mark.parametrize("quote,valid", [("Finance approved $5000", True), ("Finance approved $9000", False)])
def test_grounding(tmp_path, monkeypatch, quote, valid):
    path = database(tmp_path)
    def request(url, data=None, timeout=30):
        if url.endswith("/models"):
            return {"data":[{"id":"chat"}]}
        return {"choices":[{"message":{"content":json.dumps({"excerpts":[{"citation":1,"quote":quote}]})}}]}
    monkeypatch.setattr(history, "_json_request", request)
    if valid:
        assert quote in history.answer_history(path, "budget", "http://localhost:8080/v1")["answer"]
    else:
        with pytest.raises(ValueError, match="unsupported evidence"):
            history.answer_history(path, "budget", "http://localhost:8080/v1")


def test_no_match_and_cloud_rejected(tmp_path, monkeypatch):
    path = database(tmp_path)
    monkeypatch.setattr(history, "_json_request", lambda *a,**k: pytest.fail("Unexpected network request"))
    assert history.answer_history(path, "zebra", "http://localhost:8080/v1")["answer"] == history.NO_ANSWER
    with pytest.raises(ValueError, match="local"):
        history.retrieve(path, "budget", embedding_url="https://example.com/v1")

def test_embedding_cache_incremental_and_model_isolation(tmp_path, monkeypatch):
    path = database(tmp_path)
    batches = []
    def request(url, data=None, timeout=30):
        if url.endswith("/models"):
            return {"data":[{"id":"embed-a"},{"id":"embed-b"}]}
        batches.append((data["model"], list(data["input"])))
        return {"data":[{"index":i,"embedding":[1,0]} for i,t in enumerate(data["input"])]}
    monkeypatch.setattr(history, "_json_request", request)
    url = "http://127.0.0.1:8081/v1"
    history.retrieve(path, "budget", embedding_url=url)
    assert sorted(len(b[1]) for b in batches) == [1,2]
    batches.clear()
    history.retrieve(path, "budget", embedding_url=url)
    assert batches == [("embed-a", ["budget"])]
    import_meeting(path, SimpleNamespace(source_filename="new.txt",source_type="txt",transcript_text="New schedule"))
    batches.clear()
    history.retrieve(path, "budget", embedding_url=url)
    assert batches == [("embed-a", ["budget"]), ("embed-a", ["New schedule"])]
    batches.clear()
    history.retrieve(path, "budget", embedding_url=url, embedding_model="embed-b")
    assert sorted(len(b[1]) for b in batches) == [1,3]


def test_changed_chunk_invalidates_vector(tmp_path, monkeypatch):
    path = database(tmp_path)
    batches = []
    def request(url, data=None, timeout=30):
        if url.endswith("/models"):
            return {"data":[{"id":"embed"}]}
        batches.extend(data["input"])
        return {"data":[{"index":i,"embedding":[1,0]} for i,t in enumerate(data["input"])]}
    monkeypatch.setattr(history, "_json_request", request)
    url = "http://localhost:8081/v1"
    history.retrieve(path, "budget", embedding_url=url)
    with history._connection(path) as conn:
        conn.execute("UPDATE meetings SET transcript_text=? WHERE title=?", ("Revised budget", "budget.txt"))
    batches.clear()
    history.retrieve(path, "budget", embedding_url=url)
    assert batches == ["budget", "Revised budget"]
    with history._connection(path) as conn:
        assert conn.execute("SELECT count(*) FROM chunk_embeddings").fetchone()[0] == 2


@pytest.mark.parametrize("recover",[True,False])
def test_malformed_history_json_retry(tmp_path,monkeypatch,recover):
    path=database(tmp_path)
    calls=[]
    def request(url,data=None,timeout=30):
        if url.endswith("/models"):
            return {"data":[{"id":"chat"}]}
        calls.append(data["response_format"])
        content=json.dumps({"excerpts":[{"citation":1,"quote":"Finance approved $5000"}]}) if recover and len(calls)==2 else '{"excerpts":['
        return {"choices":[{"message":{"content":content}}]}
    monkeypatch.setattr(history,"_json_request",request)
    if recover:
        result=history.answer_history(path,"budget","http://localhost:8080/v1")
        assert result["generation_attempts"]==2
        assert len(result["generation_errors"])==1
        assert "Finance approved $5000" in result["answer"]
    else:
        with pytest.raises(ValueError,match="after two attempts"):
            history.answer_history(path,"budget","http://localhost:8080/v1")
    assert len(calls)==2 and all("schema" in call for call in calls)
