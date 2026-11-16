"""Local OpenAI-compatible LLM diagnostics. No cloud connections allowed."""
from __future__ import annotations

import json
import re
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit


def normalized_local_base_url(raw: str) -> str:
    """Only permit an explicit local HTTP API to avoid accidental cloud traffic."""
    url = raw.strip().rstrip("/")
    parts = urlsplit(url)
    if (
        parts.scheme != "http"
        or parts.hostname not in {"localhost", "127.0.0.1", "::1"}
        or parts.username is not None
        or parts.password is not None
        or parts.query
        or parts.fragment
        or parts.path not in {"", "/", "/v1"}
    ):
        raise ValueError("LLM URL must be a local HTTP address such as http://127.0.0.1:1234/v1")
    if parts.port is None:
        raise ValueError("Include the local LLM server port.")
    return url


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Do not allow a localhost server to redirect health checks elsewhere."""

    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None


def _json_request(url: str, data: dict | None = None, timeout: int = 30) -> dict:
    body = None if data is None else json.dumps(data).encode("utf-8")
    request = urllib.request.Request(
        url, data=body,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="GET" if body is None else "POST",
    )
    try:
        with urllib.request.build_opener(_NoRedirect).open(request, timeout=timeout) as response:
            result = json.load(response)
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise RuntimeError(f"Local LLM request failed: {exc}") from exc
    if not isinstance(result, dict):
        raise RuntimeError("Local LLM returned an unexpected response format.")
    return result


def wait_for_local_model(base_url: str, expected_model: str, timeout: int = 90) -> str:
    """Wait until a localhost llama.cpp server is ready and exposes our model."""
    base = normalized_local_base_url(base_url)
    deadline = time.monotonic() + timeout
    last_error = "Server is starting"
    while time.monotonic() < deadline:
        try:
            health = _json_request(base.removesuffix("/v1") + "/health", timeout=2)
            if health.get("status") != "ok":
                last_error = f"Server not ready: {health.get('status', 'unknown')}"
                time.sleep(0.5)
                continue
            models = _json_request(base + "/models", timeout=2).get("data", [])
            identifiers = [m.get("id") for m in models if isinstance(m, dict)]
            # Server alias or model path may be returned; require matching filename.
            matched = next(
                (mid for mid in identifiers if isinstance(mid, str)
                 and mid.rsplit("/", 1)[-1] == expected_model.rsplit("/", 1)[-1]),
                None,
            )
            if matched:
                return matched
            last_error = f"Server is ready but expected model {expected_model} is not loaded"
        except RuntimeError as error:
            last_error = str(error)
        time.sleep(0.5)
    raise TimeoutError(f"llama.cpp did not become ready: {last_error}")


def test_llm(base_url: str, model_id: str = "") -> dict[str, str]:
    """Discover a model and verify the server can actually complete a prompt."""
    base = normalized_local_base_url(base_url)
    models = _json_request(base + "/models", timeout=10).get("data", [])
    ids = [item.get("id") for item in models if isinstance(item, dict) and isinstance(item.get("id"), str)]
    chosen = model_id.strip() or (ids[0] if ids else "")
    if not chosen:
        raise RuntimeError("Server is reachable, but no model is available.")
    if model_id.strip() and chosen not in ids:
        match = next(
            (mid for mid in ids if mid.rsplit("/", 1)[-1] == chosen.rsplit("/", 1)[-1]),
            None,
        )
        if match is None:
            raise RuntimeError(f"Configured model '{chosen}' is not listed by the local server.")
        chosen = match
    response = _json_request(
        base + "/chat/completions",
        {
            "model": chosen,
            "messages": [
                {"role": "system", "content": "Reply with exactly OK."},
                {"role": "user", "content": "Health check: reply OK."},
            ],
            "temperature": 0,
            "max_tokens": 512,
            "chat_template_kwargs": {"enable_thinking": False},
            "reasoning_effort": "none",
            "stream": False,
        },
        timeout=60,
    )
    choices = response.get("choices")
    if not isinstance(choices, list) or not choices:
        raise RuntimeError("Model returned no completion choices.")
    message = choices[0].get("message", {}) if isinstance(choices[0], dict) else {}
    content = message.get("content", "") if isinstance(message, dict) else ""
    if not isinstance(content, str):
        raise RuntimeError("Model responded without usable assistant text.")
    final_answer = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL).strip()
    if not final_answer or final_answer.startswith("<think>"):
        raise RuntimeError("Model returned reasoning text but no final assistant response.")
    return {"model": chosen, "response": final_answer[:300], "url": base}
