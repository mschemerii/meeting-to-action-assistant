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
                       startup_timeout=90, log_directory=None):
    """Yield verified model and timings; always reap only our own child."""
    base = _base(url)
    if external:
        started = time.perf_counter()
        health = test_llm(base, model_id)
        yield {"mode": "external", "url": base, "model": health["model"],
               "preflight_seconds": time.perf_counter()-started,
               "startup_seconds": None, "shutdown_seconds": None}
        return

    parts = urlsplit(base)
    if parts.hostname not in ("localhost", "127.0.0.1"):
        raise ValueError("Managed llama.cpp requires IPv4 localhost")
    status = runtime_status(str(model_file), str(binary))
    if not status["model_available"] or not status["binary_available"]:
        raise RuntimeError("; ".join(status[k] for k in ("binary_error", "model_error") if status[k]))
    model_file = Path(model_file).expanduser().absolute()
    binary = Path(binary).expanduser().absolute()
    alias = model_file.name
    if model_id and Path(model_id).name != alias:
        raise ValueError(f"Requested model {model_id!r} does not match GGUF {alias!r}; supply matching --model and --model-file")
    _require_free_port(parts.port)
    base = f"http://127.0.0.1:{parts.port}/v1"
    if log_directory is not None:
        Path(log_directory).mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(prefix="llama-evaluation-", suffix=".log", dir=log_directory, delete=False) as log:
        record = {"mode": "managed", "url": base, "model": alias,
                  "model_file": str(model_file), "binary": str(binary),
                  "context_size": 8192, "log": log.name,
                  "startup_seconds": None, "preflight_seconds": None,
                  "shutdown_seconds": None}
        print(f"llama.cpp log: {log.name}", flush=True)
        process = None
        started = time.perf_counter()
        try:
            process = subprocess.Popen(
                [str(binary), "--host", "127.0.0.1", "--port", str(parts.port),
                 "-m", str(model_file), "-c", "8192", "--jinja", "--alias", alias],
                stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
            _wait_ready(process, base, alias, startup_timeout)
            record["startup_seconds"] = time.perf_counter()-started
            started = time.perf_counter()
            health = test_llm(base, alias)
            if process.poll() is not None:
                raise RuntimeError("Owned llama-server exited during preflight")
            record["model"] = health["model"]
            record["preflight_seconds"] = time.perf_counter()-started
            yield record
        finally:
            if process is not None:
                started = time.perf_counter()
                _stop(process)
                record["shutdown_seconds"] = time.perf_counter()-started
