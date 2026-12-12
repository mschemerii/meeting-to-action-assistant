"""Headless lifecycle tests using fake child processes; no real model required."""
import subprocess
import pytest
from meeting_to_action import evaluation_runtime as runtime


class Child:
    returncode = None

    def __init__(self):
        self.terminated = False
        self.killed = False
        self.waited = False

    def poll(self):
        return self.returncode

    def terminate(self):
        self.terminated = True

    def wait(self, timeout):
        self.waited = True
        self.returncode = 0
        return 0

    def kill(self):
        self.killed = True


@pytest.fixture
def managed(tmp_path, monkeypatch):
    child = Child()
    monkeypatch.setattr(runtime, "runtime_status", lambda *a: {
        "model_available": True, "binary_available": True})
    monkeypatch.setattr(runtime, "_require_free_port", lambda port: None)
    monkeypatch.setattr(runtime, "_wait_ready", lambda *a: None)
    monkeypatch.setattr(runtime, "test_llm", lambda url, model: {"model":model})
    def spawn(command, **kwargs):
        assert command[command.index("--host")+1] == "127.0.0.1"
        assert command[command.index("--alias")+1] == "model.gguf"
        return child
    monkeypatch.setattr(runtime.subprocess, "Popen", spawn)
    options = dict(binary=tmp_path/"llama-server", model_file=tmp_path/"model.gguf",
                   log_directory=tmp_path)
    return child, options


def test_managed_server_stops_after_success(managed):
    child, options = managed
    with runtime.evaluation_runtime("http://localhost:8080/v1","model.gguf",**options) as record:
        assert record["model"] == "model.gguf"
        assert record["startup_seconds"] is not None
        assert not child.terminated
    assert child.terminated and child.waited
    assert record["shutdown_seconds"] is not None


def test_managed_server_stops_after_evaluation_error(managed):
    child, options = managed
    with pytest.raises(ValueError, match="benchmark failed"):
        with runtime.evaluation_runtime("http://localhost:8080/v1","model.gguf",**options):
            raise ValueError("benchmark failed")
    assert child.terminated and child.waited


def test_preflight_failure_cleans_up(managed, monkeypatch):
    child, options = managed
    def fail(*args):
        raise RuntimeError("No completion")
    monkeypatch.setattr(runtime,"test_llm",fail)
    with pytest.raises(RuntimeError, match="No completion"):
        with runtime.evaluation_runtime("http://localhost:8080/v1","model.gguf",**options):
            pytest.fail("Preflight must prevent evaluation")
    assert child.terminated and child.waited


def test_external_server_is_not_spawned_or_stopped(monkeypatch):
    monkeypatch.setattr(runtime,"test_llm",lambda url, model: {"model":"existing"})
    monkeypatch.setattr(runtime.subprocess,"Popen",lambda *a,**k: pytest.fail("Unexpected spawn"))
    with runtime.evaluation_runtime("http://localhost:8080/v1","existing",
                                    binary="",model_file="",external=True) as record:
        assert record["mode"] == "external"
    assert record["shutdown_seconds"] is None


def test_wrong_model_rejected_before_spawn(managed):
    child, options = managed
    with pytest.raises(ValueError,match="does not match"):
        with runtime.evaluation_runtime("http://localhost:8080/v1","wrong.gguf",**options):
            pytest.fail("Wrong model accepted")
    assert not child.terminated


def test_port_conflict_prevents_start(managed, monkeypatch):
    child, options = managed
    def occupied(port):
        raise RuntimeError("Port occupied")
    monkeypatch.setattr(runtime,"_require_free_port",occupied)
    with pytest.raises(RuntimeError,match="occupied"):
        with runtime.evaluation_runtime("http://localhost:8080/v1","model.gguf",**options):
            pytest.fail("Port conflict ignored")
    assert not child.terminated


def test_forced_shutdown_reaps_child():
    child = Child()
    def wait(timeout):
        if not child.killed:
            raise subprocess.TimeoutExpired("llama-server",timeout)
        child.waited = True
        child.returncode = -9
    child.wait = wait
    runtime._stop(child)
    assert child.terminated and child.killed and child.waited


def test_shared_launch_contract():
    generation=runtime.server_arguments("chat.gguf",8080,"chat")
    dense=runtime.server_arguments("embed.gguf",8081,"embed",embedding=True)
    assert "--jinja" in generation and "--embedding" not in generation
    assert "--embedding" in dense and "--jinja" not in dense
    assert dense[dense.index("--pooling")+1]=="cls"
    assert dense[dense.index("--port")+1]=="8081"


@pytest.mark.parametrize("fail_search",[False,True])
def test_embedding_scope_cleans_up(managed,monkeypatch,fail_search):
    from meeting_to_action import history
    child,options=managed
    options["model_file"].write_bytes(b"GGUF")
    monkeypatch.setattr(history,"_model",lambda base,alias:alias)
    monkeypatch.setattr(history,"embeddings",lambda *a:[[1.0,0.0]])
    def search():
        with runtime.evaluation_runtime("http://127.0.0.1:8081/v1","model.gguf",embedding=True,**options) as record:
            assert record["role"]=="embedding"
            assert record["dimensions"]==2
            if fail_search:
                raise ValueError("search failed")
        assert record["shutdown_seconds"] is not None
    if fail_search:
        with pytest.raises(ValueError,match="search failed"):
            search()
    else:
        search()
    assert child.terminated and child.waited
