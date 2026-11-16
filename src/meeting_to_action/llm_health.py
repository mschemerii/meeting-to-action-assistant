"""Local OpenAI-compatible LLM diagnostics. No cloud connections allowed."""
from __future__ import annotations

import json
import re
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


def test_llm(base_url: str, model_id: str = "") -> dict[str, str]:
    """Discover a model and verify the server can actually complete a prompt."""
    base = normalized_local_base_url(base_url)
    models = _json_request(base + "/models", timeout=10).get("data", [])
    ids = [item.get("id") for item in models if isinstance(item, dict) and isinstance(item.get("id"), str)]
    chosen = model_id.strip() or (ids[0] if ids else "")
    if not chosen:
        raise RuntimeError("Server is reachable, but no model is available.")
    if model_id.strip() and chosen not in ids:
        raise RuntimeError(f"Configured model '{chosen}' is not listed by the local server.")
    response = _json_request(
        base + "/chat/completions",
        {
            "model": chosen,
            "messages": [
                {"role": "system", "content": "Reply with exactly OK."},
                {"role": "user", "content": "Health check: reply OK."},
            ],
            "temperature": 0,
            "max_tokens": 256,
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
