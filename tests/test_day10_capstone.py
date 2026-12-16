"""Day 10 - capstone triage API, end to end against the fake Groq server.

The chapter's own unit tests (devops-ai-capstone/tests) mock the model call.
Here the real HTTP server, the real agent loop, and the real Groq client code
all run; only the model's answers are scripted.
"""

import json
import threading
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

import app  # devops-ai-capstone/ is on pythonpath via pytest.ini
from conftest import REPO


@pytest.fixture
def api(fake_groq, monkeypatch):
    monkeypatch.setattr(app, "API_URL", fake_groq.url)
    server = ThreadingHTTPServer(("127.0.0.1", 0), app.TriageHandler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()
    server.server_close()
    thread.join()


def post(url, payload, content_type="application/json"):
    data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    request = Request(url, data=data, headers={"Content-Type": content_type}, method="POST")
    with urlopen(request, timeout=5) as response:
        return response.status, json.loads(response.read())


def test_capstone_snapshot_matches_day5_snapshot():
    day5 = REPO / "observability-incident-response/incident_snapshot.json"
    day10 = REPO / "devops-ai-capstone/incident_snapshot.json"
    assert json.loads(day5.read_text()) == json.loads(day10.read_text())


def test_full_investigation_uses_all_three_tools(api, fake_groq, snapshot):
    fake_groq.tool_call("get_incident_overview", {})
    fake_groq.tool_call("get_metric_trend", {"metric": "database_connections_percent"})
    fake_groq.tool_call("search_log_samples", {"query": "database"})
    fake_groq.reply("Facts: DB pool hit 96% after the 14:00 deploy. Hypothesis: pool exhaustion.")

    status, body = post(api + "/triage", snapshot)

    assert status == 200
    assert body["incident_id"] == "demo-incident-001"
    assert "pool exhaustion" in body["triage"]
    assert body["actions_taken"] == []

    # The model got exactly what the snapshot says, nothing more.
    assert len(fake_groq.requests) == 4
    overview = fake_groq.tool_results(1)[0]
    assert overview["timeline"][0]["event"].startswith("Deployment checkout-api version 2.4.1")
    trend = fake_groq.tool_results(2)[1]
    assert [p["database_connections_percent"] for p in trend] == [54, 91, 96]
    logs = fake_groq.tool_results(3)[2]
    assert {entry["time"] for entry in logs} == {"14:04:51", "14:05:12"}

    # Auth header and tool schema were sent on every round trip.
    assert all(h["Authorization"] == "Bearer test-key-not-real" for h in fake_groq.headers)
    assert all(len(r["tools"]) == 3 for r in fake_groq.requests)


def test_disallowed_tool_becomes_502(api, fake_groq, snapshot):
    fake_groq.tool_call("run_shell_command", {"cmd": "kubectl delete pod --all"})
    with pytest.raises(HTTPError) as raised:
        post(api + "/triage", snapshot)
    assert raised.value.code == 502
    assert "not allowed" in json.loads(raised.value.read())["error"]


def test_runaway_agent_is_capped(api, fake_groq, snapshot):
    for _ in range(app.MAX_TOOL_CALLS):
        fake_groq.tool_call("get_incident_overview", {})
    with pytest.raises(HTTPError) as raised:
        post(api + "/triage", snapshot)
    assert raised.value.code == 502
    assert len(fake_groq.requests) == app.MAX_TOOL_CALLS


def test_upstream_outage_becomes_502(api, fake_groq, snapshot):
    fake_groq.error(503)
    with pytest.raises(HTTPError) as raised:
        post(api + "/triage", snapshot)
    assert raised.value.code == 502
    assert "HTTP 503" in json.loads(raised.value.read())["error"]


@pytest.mark.parametrize(
    "payload, content_type, code",
    [
        (b"{}", "text/plain", 415),
        (b"not json", "application/json", 400),
        (b"[]", "application/json", 400),
        (b'{"incident": {}, "timeline": [], "metrics": []}', "application/json", 400),
    ],
)
def test_bad_requests_never_reach_the_model(api, fake_groq, payload, content_type, code):
    with pytest.raises(HTTPError) as raised:
        post(api + "/triage", payload, content_type)
    assert raised.value.code == code
    assert fake_groq.requests == []


def test_missing_api_key_is_503(api, fake_groq, snapshot, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY")
    with pytest.raises(HTTPError) as raised:
        post(api + "/triage", snapshot)
    assert raised.value.code == 503
