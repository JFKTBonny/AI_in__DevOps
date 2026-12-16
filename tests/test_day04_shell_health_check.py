"""Day 4 - ai_health_check.sh, run for real with a fake `curl` on PATH.

The script collects real (read-only) metrics from this machine; only the
Groq call is intercepted. The fake curl records the request body it was
given and prints a canned Chat Completions response.
"""

import json
import os
import shutil
import subprocess
import sys

import pytest

from conftest import REPO

SCRIPT = REPO / "ai-assisted-shell-scripting/ai_health_check.sh"

pytestmark = pytest.mark.skipif(
    not sys.platform.startswith("linux") or shutil.which("jq") is None,
    reason="needs Linux and jq",
)

FAKE_CURL = """#!/usr/bin/env bash
# Save the --data payload, then answer like Groq (or fail if asked to).
while (($#)); do
  if [[ "$1" == "--data" ]]; then printf '%s' "$2" > "$FAKE_CURL_LOG"; fi
  shift
done
if [[ -n "${FAKE_CURL_FAIL:-}" ]]; then echo '{"error":"down"}'; exit 22; fi
printf '%s' "$FAKE_CURL_REPLY"
"""


@pytest.fixture
def run(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    curl = bin_dir / "curl"
    curl.write_text(FAKE_CURL)
    curl.chmod(0o755)
    log = tmp_path / "request.json"

    def _run(*args, reply="Load is normal; root disk is fine.", **env_overrides):
        env = {
            **os.environ,
            "PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
            "GROQ_API_KEY": "test-key-not-real",
            "FAKE_CURL_LOG": str(log),
            "FAKE_CURL_REPLY": json.dumps({"choices": [{"message": {"content": reply}}]}),
        }
        env.pop("GROQ_MODEL", None)
        env.update(env_overrides)
        result = subprocess.run(
            ["bash", str(SCRIPT), *args], env=env, capture_output=True, text=True, timeout=60
        )
        request = json.loads(log.read_text()) if log.exists() else None
        return result, request

    return _run


def test_collects_metrics_and_prints_ai_summary(run):
    result, request = run()
    assert result.returncode == 0, result.stderr
    assert "AI summary" in result.stdout
    assert "Load is normal" in result.stdout

    prompt = request["messages"][0]["content"]
    assert "read-only Linux health check" in prompt
    metrics = json.loads(prompt.split("Health data follows as JSON: ", 1)[1])
    assert metrics["cpu_cores"] >= 1
    assert metrics["root_filesystem"]["used_percent"].endswith("%")
    assert metrics["service"] is None
    assert request["model"] == "llama-3.3-70b-versatile"


def test_service_flag_adds_service_state(run):
    if shutil.which("systemctl") is None:
        pytest.skip("no systemctl")
    result, request = run("--service", "definitely-not-a-real-unit")
    assert result.returncode == 0, result.stderr
    prompt = request["messages"][0]["content"]
    metrics = json.loads(prompt.split("Health data follows as JSON: ", 1)[1])
    assert metrics["service"]["name"] == "definitely-not-a-real-unit"
    assert metrics["service"]["state"] in {"inactive", "unknown", "failed"}


def test_model_override(run):
    result, request = run(GROQ_MODEL="llama-test")
    assert result.returncode == 0
    assert request["model"] == "llama-test"


def test_api_failure_exits_1(run):
    result, _ = run(FAKE_CURL_FAIL="1")
    assert result.returncode == 1
    assert "Groq API request failed" in result.stderr


def test_empty_reply_exits_1(run):
    result, _ = run(reply="")
    assert result.returncode == 1
    assert "did not contain assistant text" in result.stderr


@pytest.mark.parametrize(
    "args, message",
    [(["--service"], "requires a service name"), (["--bogus"], "unknown option")],
)
def test_bad_arguments_exit_2(run, args, message):
    result, request = run(*args)
    assert result.returncode == 2
    assert message in result.stderr
    assert request is None  # nothing was sent


def test_missing_key_exits_2_before_sending(run):
    result, request = run(GROQ_API_KEY="")
    assert result.returncode == 2
    assert request is None


# --- --metrics-file / --dry-run ------------------------------------------------

SAMPLE = REPO / "ai-assisted-shell-scripting/sample_metrics_degraded.json"


def test_metrics_file_is_sent_instead_of_live_metrics(run):
    result, request = run("--metrics-file", str(SAMPLE), reply="Load is 3x cores.")
    assert result.returncode == 0, result.stderr
    assert "Load is 3x cores." in result.stdout
    prompt = request["messages"][0]["content"]
    metrics = json.loads(prompt.split("Health data follows as JSON: ", 1)[1])
    assert metrics == json.loads(SAMPLE.read_text())


def test_dry_run_needs_no_key_and_sends_nothing(run):
    result, request = run("--metrics-file", str(SAMPLE), "--dry-run", GROQ_API_KEY="")
    assert result.returncode == 0, result.stderr
    assert request is None
    assert "would be sent to Groq (not sent)" in result.stdout
    assert '"load_average_1_5_15_minutes": "11.84 9.20 3.15"' in result.stdout


def test_dry_run_on_live_host(run):
    result, request = run("--dry-run", GROQ_API_KEY="")
    assert result.returncode == 0, result.stderr
    assert request is None
    assert "Collected health metrics" in result.stdout


@pytest.mark.parametrize(
    "content, message",
    [("not json", "must contain a JSON object"), ("[1, 2]", "must contain a JSON object")],
)
def test_bad_metrics_file(run, tmp_path, content, message):
    bad = tmp_path / "bad.json"
    bad.write_text(content)
    result, request = run("--metrics-file", str(bad))
    assert result.returncode == 2
    assert message in result.stderr
    assert request is None


def test_missing_metrics_file(run, tmp_path):
    result, _ = run("--metrics-file", str(tmp_path / "nope.json"))
    assert result.returncode == 2
    assert "not found" in result.stderr


def test_metrics_file_and_service_are_exclusive(run):
    result, _ = run("--metrics-file", str(SAMPLE), "--service", "ssh")
    assert result.returncode == 2
    assert "cannot be combined" in result.stderr
