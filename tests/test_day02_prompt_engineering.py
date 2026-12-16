"""Day 2 - prompt-engineering scripts and their shared Groq client."""

import runpy
import sys

import pytest

from conftest import REPO

CHAPTER = REPO / "prompt-engineering"

# script -> phrases its prompt must keep (the safety guardrails each one teaches)
SCRIPTS = {
    "zero_shot_explain_kubectl.py": ["kubectl get pods", "read-only"],
    "zero_shot_backup_logs.py": ["dry-run", "--apply", "never delete source"],
    "few_shot_delete_old_logs.py": ["Example 1", "Example 2", "--apply", "symlinks"],
    "multi_shot_scale_deployment.py": ["kubectl create deployment", "five replicas", "namespace"],
    "step_by_step_debug_backup.py": ["permission denied", "read-only checks", "sudo"],
    "step_by_step_debug_crashloop.py": ["CrashLoopBackOff", "--previous", "human-review"],
}


@pytest.fixture
def groq_client(fake_groq, monkeypatch):
    monkeypatch.syspath_prepend(str(CHAPTER))
    monkeypatch.delitem(sys.modules, "groq_client", raising=False)
    import groq_client

    monkeypatch.setattr(groq_client, "API_URL", fake_groq.url)
    return groq_client


@pytest.mark.parametrize("script, must_contain", SCRIPTS.items())
def test_each_script_sends_its_prompt_and_prints_reply(
    script, must_contain, groq_client, fake_groq, capsys
):
    fake_groq.reply(f"draft answer for {script}")
    runpy.run_path(str(CHAPTER / script), run_name="__main__")

    assert capsys.readouterr().out.strip() == f"draft answer for {script}"
    request = fake_groq.requests[0]
    prompt = request["messages"][0]["content"]
    for phrase in must_contain:
        assert phrase in prompt, f"{script} prompt lost guardrail: {phrase!r}"
    assert request["temperature"] == 0.2


def test_every_script_in_chapter_is_covered():
    on_disk = {p.name for p in CHAPTER.glob("*.py")} - {"groq_client.py"}
    assert on_disk == set(SCRIPTS)


def test_client_requires_key(groq_client, monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY")
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        groq_client.generate("hi")


def test_client_surfaces_http_errors(groq_client, fake_groq):
    fake_groq.error(429, '{"error": "rate limited"}')
    with pytest.raises(RuntimeError, match="HTTP 429.*rate limited"):
        groq_client.generate("hi")


def test_client_model_override(groq_client, fake_groq, monkeypatch):
    monkeypatch.setenv("GROQ_MODEL", "llama-test")
    fake_groq.reply("ok")
    groq_client.generate("hi")
    assert fake_groq.requests[0]["model"] == "llama-test"


def test_client_unreachable(groq_client, monkeypatch):
    monkeypatch.setattr(groq_client, "API_URL", "http://127.0.0.1:9/nope")
    with pytest.raises(RuntimeError, match="Could not reach"):
        groq_client.generate("hi")
