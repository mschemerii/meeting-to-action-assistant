"""Local benchmark runtime; never terminate an externally owned server."""
from contextlib import contextmanager
from pathlib import Path
import socket
import subprocess
import tempfile
import time
from urllib.parse import urlsplit

from meeting_to_action.llm_health import normalized_local_base_url, _json_request, test_llm
from meeting_to_action.local_runtime import runtime_status


def _base(url):
    base = normalized_local_base_url(url)
    return base if base.endswith("/v1") else base + "/v1"


def _require_free_port(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            probe.bind(("127.0.0.1", port))
        except OSError as exc:
            raise RuntimeError(f"Port {port} is occupied. Close the desktop app or use --external-server with the existing model.") from exc


def _wait_ready(process, base, alias, timeout):
    deadline = time.monotonic() + timeout
    error = "Waiting for model"
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"llama-server exited with code {process.returncode}")
        try:
            health = _json_request(base.removesuffix("/v1") + "/health", timeout=2)
            if health.get("status") == "ok":
                models = _json_request(base + "/models", timeout=2).get("data", [])
                if any(isinstance(m, dict) and m.get("id") == alias for m in models):
                    if process.poll() is not None:
                        raise RuntimeError("Owned llama-server exited during startup")
                    return
            error = "Server or requested model not ready"
        except RuntimeError as exc:
            error = str(exc)
        time.sleep(0.5)
    raise TimeoutError(f"llama.cpp startup timed out: {error}")


def _stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


@contextmanager
def evaluation_runtime(url, model_id, *, binary, model_file, external=False,
                       startup_timeout=90, log_directory=None, embedding=False):
    """Yield verified model and timings; always reap only our own child."""
    base = _base(url)
    def preflight(base, alias):
        if not embedding:
            return test_llm(base, alias)
        from meeting_to_action.history import _model, embeddings
        selected = _model(base, alias)
        vector = embeddings(base, selected, ['Local embedding preflight'])[0]
        return {'model': selected, 'dimensions': len(vector)}
    def preflight(base, alias):
        if not embedding:
            return test_llm(base, alias)
        from meeting_to_action.history import _model, embeddings
        selected = _model(base, alias)
        vector = embeddings(base, selected, ["Local embedding preflight"])[0]
        return {"model": selected, "dimensions": len(vector)}

    if external:
        started = time.perf_counter()
        health = preflight(base, model_id)
        yield {"mode": "external", "url": base, "model": health["model"],
               "preflight_seconds": time.perf_counter()-started,
               "startup_seconds": None, "shutdown_seconds": None}
        return

    parts = urlsplit(base)
    if parts.hostname not in ("localhost", "127.0.0.1"):
        raise ValueError("Managed llama.cpp requires IPv4 localhost")
    status = runtime_status(str(model_file), str(binary))
    if embedding and not status["model_available"]:
        from meeting_to_action.local_runtime import _inspect
        size, readable, error = _inspect(Path(model_file).expanduser())
        status["model_available"] = readable and size > 1_000_000
        status["model_error"] = None if status["model_available"] else error or "Embedding GGUF too small"
    if embedding:
        candidate = Path(model_file).expanduser()
        try:
            with candidate.open("rb") as handle:
                valid = handle.read(4) == b"GGUF"
        except OSError:
            valid = False
        status["model_available"] = valid
        status["model_error"] = None if valid else f"Missing or invalid embedding GGUF: {candidate}"
    if not status["model_available"] or not status["binary_available"]:
        raise RuntimeError("; ".join(status[k] for k in ("binary_error", "model_error") if status[k]))
    model_file = Path(model_file).expanduser().absolute()
    binary = Path(binary).expanduser().absolute()
    alias = (model_id or model_file.name) if embedding else model_file.name
    if not embedding and model_id and Path(model_id).name != alias:
        raise ValueError(f"Requested model {model_id!r} does not match GGUF {alias!r}; supply matching --model and --model-file")
    _require_free_port(parts.port)
    base = f"http://127.0.0.1:{parts.port}/v1"
    if log_directory is not None:
        Path(log_directory).mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(prefix="llama-evaluation-", suffix=".log", dir=log_directory, delete=False) as log:
        record = {"mode": "managed", "url": base, "model": alias,
                  "model_file": str(model_file), "binary": str(binary),
                  "context_size": 8192, "log": log.name, "role": "embedding" if embedding else "generation", "role": "embedding" if embedding else "generation",
                  "startup_seconds": None, "preflight_seconds": None,
                  "shutdown_seconds": None}
        print(f"llama.cpp log: {log.name}", flush=True)
        process = None
        started = time.perf_counter()
        try:
            process = subprocess.Popen(
                [str(binary), "--host", "127.0.0.1", "--port", str(parts.port),
                 "-m", str(model_file), "-c", "8192", "--alias", alias] + (["--embedding", "--pooling", "cls", "-b", "8192", "-ub", "8192"] if embedding else ["--jinja"]),
                stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
            _wait_ready(process, base, alias, startup_timeout)
            record["startup_seconds"] = time.perf_counter()-started
            started = time.perf_counter()
            health = preflight(base, alias)
            if process.poll() is not None:
                raise RuntimeError("Owned llama-server exited during preflight")
            record["model"] = health["model"]
            if embedding:
                record["dimensions"] = health["dimensions"]
            if embedding:
                record["dimensions"] = health["dimensions"]
            record["preflight_seconds"] = time.perf_counter()-started
            yield record
        finally:
            if process is not None:
                started = time.perf_counter()
                _stop(process)
                record["shutdown_seconds"] = time.perf_counter()-started
