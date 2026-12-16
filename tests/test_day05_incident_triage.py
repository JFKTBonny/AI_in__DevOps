"""Day 5 - single-shot incident summary of the checkout-api snapshot."""

import json

import pytest

from conftest import REPO, load_module

triage = load_module("observability-incident-response/triage_incident.py", "triage_incident")


@pytest.fixture
def groq(fake_groq, monkeypatch):
    monkeypatch.setattr(triage, "API_URL", fake_groq.url)
    return fake_groq


def test_cli_sends_whole_snapshot_and_prints_summary(groq, monkeypatch, capsys, snapshot):
    groq.reply("Impact: 5xx at 10.1% by 14:10. Check DB pool metrics first.")
    monkeypatch.setattr("sys.argv", ["triage_incident.py"])

    assert triage.main() == 0

    out = capsys.readouterr().out
    assert "AI-assisted incident triage" in out
    assert "Check DB pool" in out
    request = groq.requests[0]
    assert request["model"] == triage.DEFAULT_MODEL
    prompt = request["messages"][0]["content"]
    assert "read-only checks" in prompt
    assert json.dumps(snapshot, indent=2) in prompt


def test_groq_model_env_override(groq, monkeypatch, capsys):
    groq.reply("ok")
    monkeypatch.setenv("GROQ_MODEL", "some-other-model")
    monkeypatch.setattr("sys.argv", ["triage_incident.py"])
    assert triage.main() == 0
    assert groq.requests[0]["model"] == "some-other-model"


@pytest.mark.parametrize(
    "content, error",
    [("not json", "not valid JSON"), ("[1, 2]", "must contain a JSON object")],
)
def test_bad_snapshot_files(tmp_path, content, error):
    path = tmp_path / "snap.json"
    path.write_text(content)
    with pytest.raises(RuntimeError, match=error):
        triage.load_snapshot(path)


def test_missing_snapshot_file(tmp_path):
    with pytest.raises(RuntimeError, match="Could not read"):
        triage.load_snapshot(tmp_path / "nope.json")


def test_empty_model_answer_is_an_error(groq, monkeypatch, capsys):
    groq.reply("   ")
    monkeypatch.setattr("sys.argv", ["triage_incident.py"])
    assert triage.main() == 1
    assert "empty" in capsys.readouterr().err


def test_too_many_args_exits_2(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["triage_incident.py", "a.json", "b.json"])
    assert triage.main() == 2


def test_default_snapshot_path_points_at_chapter_file():
    assert triage.DEFAULT_SNAPSHOT == REPO / "observability-incident-response/incident_snapshot.json"
