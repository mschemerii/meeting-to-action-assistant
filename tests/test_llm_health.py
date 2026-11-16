"""Test LLM HTTP health without any external model."""
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
import pytest
from meeting_to_action.llm_health import normalized_local_base_url, test_llm as probe_llm

@pytest.mark.parametrize("url", [
    "https://api.example.com/v1", "http://example.com:1234/v1",
    "http://127.0.0.1:1234/other", "http://127.0.0.1/v1", "file:///tmp/model",
])
def test_rejects_nonlocal_urls(url):
    with pytest.raises(ValueError):
        normalized_local_base_url(url)

def test_mock_llm_response():
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass
        def do_GET(self):
            assert self.path == "/v1/models"
            payload = json.dumps({"data":[{"id":"test-local-model"}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.end_headers()
            self.wfile.write(payload)
        def do_POST(self):
            assert self.path == "/v1/chat/completions"
            length = int(self.headers.get("Content-Length","0"))
            data = json.loads(self.rfile.read(length))
            assert data["model"] == "test-local-model"
            assert data["chat_template_kwargs"]["enable_thinking"] is False
            assert data["reasoning_effort"] == "none"
            payload = json.dumps({"choices":[{"message":{"role":"assistant","content":"OK"}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.end_headers()
            self.wfile.write(payload)
    server = ThreadingHTTPServer(("127.0.0.1",0),Handler)
    thread = Thread(target=server.serve_forever,daemon=True)
    thread.start()
    try:
        result = probe_llm(f"http://127.0.0.1:{server.server_port}/v1")
        assert result["model"] == "test-local-model"
        assert result["response"] == "OK"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
