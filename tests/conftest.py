"""Shared fixtures for the repo-wide "moonwalk" test suite.

Every chapter is exercised against one practical scenario:

    checkout-api v2.4.1 is deployed at 14:00, latency and 5xx errors climb,
    the database pool saturates, and the CI run for the fix fails on an
    expired-coupon test.

Nothing here talks to a real LLM. A local HTTP server impersonates the Groq
Chat Completions endpoint so the scripts' real HTTP, JSON, and tool-calling
code paths run end to end without an API key or network access.
"""

import importlib.util
import json
import sys
import threading
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent


class FakeGroq:
    """A scripted stand-in for https://api.groq.com/openai/v1/chat/completions."""

    def __init__(self):
        self.requests = []  # decoded JSON bodies, in order
        self.headers = []  # request headers, in order
        self._script = deque()
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self.url = (
            f"http://127.0.0.1:{self._server.server_port}/openai/v1/chat/completions"
        )

    # --- scripting -----------------------------------------------------------
    def reply(self, content):
        """Queue a plain assistant text reply."""
        self._script.append((200, {"role": "assistant", "content": content}))

    def tool_call(self, name, arguments, call_id=None):
        """Queue an assistant turn that requests one tool call."""
        call_id = call_id or f"call-{len(self._script) + 1}"
        self._script.append(
            (
                200,
                {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": call_id,
                            "type": "function",
                            "function": {
                                "name": name,
                                "arguments": json.dumps(arguments),
                            },
                        }
                    ],
                },
            )
        )

    def error(self, status, body='{"error": "boom"}'):
        """Queue an HTTP error response."""
        self._script.append((status, body))

    # --- inspection ----------------------------------------------------------
    def tool_results(self, request_index):
        """Return decoded tool-result messages sent in a given request."""
        return [
            json.loads(m["content"])
            for m in self.requests[request_index]["messages"]
            if m.get("role") == "tool"
        ]

    # --- plumbing ------------------------------------------------------------
    def _handler(self):
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                fake.requests.append(json.loads(self.rfile.read(length)))
                fake.headers.append(dict(self.headers))
                if fake._script:
                    status, payload = fake._script.popleft()
                else:
                    status, payload = 500, '{"error": "fake Groq script exhausted"}'
                if status == 200:
                    body = json.dumps({"choices": [{"message": payload}]})
                else:
                    body = payload
                data = body.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        return Handler

    def start(self):
        self._thread.start()

    def stop(self):
        self._server.shutdown()
        self._server.server_close()
        self._thread.join()


@pytest.fixture
def fake_groq(monkeypatch):
    fake = FakeGroq()
    fake.start()
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-real")
    monkeypatch.delenv("GROQ_MODEL", raising=False)
    yield fake
    fake.stop()


def load_module(relative_path, name):
    """Import a chapter script by path under a unique module name."""
    path = REPO / relative_path
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def snapshot():
    return json.loads(
        (REPO / "observability-incident-response/incident_snapshot.json").read_text()
    )
