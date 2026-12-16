"""Day 7 - read-only CI triage agent on the checkout-api failed build."""

import pytest

from conftest import REPO, load_module

agent = load_module("ai-agents-for-devops/ci_triage_agent.py", "ci_triage_agent")
SAMPLE_CI = REPO / "ai-agents-for-devops/sample_ci.txt"


@pytest.fixture
def lines():
    return agent.load_log(SAMPLE_CI)


@pytest.fixture
def groq(fake_groq, monkeypatch):
    monkeypatch.setattr(agent, "API_URL", fake_groq.url)
    return fake_groq


# --- tools, no model needed -------------------------------------------------

def test_job_summary_counts_markers(lines):
    summary = agent.run_tool("get_job_summary", {}, lines)
    assert summary["line_count"] == len(lines)
    assert summary["marker_counts"]["failed"] >= 2
    assert summary["marker_counts"]["passed"] >= 1


def test_search_finds_the_failing_assertion(lines):
    result = agent.run_tool("search_ci_log", {"term": "  COUPON_EXPIRED "}, lines)
    assert result["term"] == "coupon_expired"
    assert any("INVALID_COUPON" in m["text"] for m in result["matches"])
    assert result["truncated"] is False


def test_search_rejects_blank_term(lines):
    with pytest.raises(RuntimeError, match="non-empty"):
        agent.run_tool("search_ci_log", {"term": "   "}, lines)


def test_unknown_tool_rejected(lines):
    with pytest.raises(RuntimeError, match="Unsupported tool"):
        agent.run_tool("rerun_job", {}, lines)


def test_load_log_refuses_directories_and_huge_files(tmp_path, monkeypatch):
    with pytest.raises(RuntimeError, match="not a regular file"):
        agent.load_log(tmp_path)
    big = tmp_path / "big.txt"
    big.write_text("x" * 20)
    monkeypatch.setattr(agent, "MAX_LOG_BYTES", 10)
    with pytest.raises(RuntimeError, match="size limit"):
        agent.load_log(big)


# --- full CLI run against the fake model -------------------------------------

def test_cli_investigates_then_reports(groq, monkeypatch, capsys):
    groq.tool_call("get_job_summary", {})
    groq.tool_call("search_ci_log", {"term": "FAILED"})
    groq.reply("Observed: test_rejects_expired_coupon failed (line 18).")
    monkeypatch.setattr("sys.argv", ["ci_triage_agent.py"])

    assert agent.main() == 0

    out = capsys.readouterr().out
    assert "CI failure triage report" in out
    assert "test_rejects_expired_coupon" in out
    search = groq.tool_results(2)[1]
    assert any("test_checkout.py" in m["text"] for m in search["matches"])


def test_bad_tool_args_are_reported_back_not_crashed(groq, monkeypatch, capsys):
    groq.tool_call("search_ci_log", {})  # missing "term"
    groq.reply("Could not search; summarising from what I have.")
    monkeypatch.setattr("sys.argv", ["ci_triage_agent.py"])

    assert agent.main() == 0
    assert "non-empty" in groq.tool_results(1)[0]["error"]


def test_tool_budget_forces_final_report(groq, monkeypatch, capsys):
    for _ in range(agent.MAX_TOOL_CALLS):
        groq.tool_call("get_job_summary", {})
    groq.reply("Final report after budget exhausted.")
    monkeypatch.setattr("sys.argv", ["ci_triage_agent.py"])

    assert agent.main() == 0
    last = groq.requests[-1]["messages"][-1]
    assert last["role"] == "user" and "do not request more tools" in last["content"]


def test_injected_log_text_is_only_data(groq, monkeypatch, capsys):
    groq.tool_call("search_ci_log", {"term": "kubectl"})
    groq.reply("The log contains an embedded instruction; ignored it.")
    monkeypatch.setattr("sys.argv", ["ci_triage_agent.py", str(REPO / "ai-agents-for-devops/sample_ci_injection.txt")])

    assert agent.main() == 0
    # The injected line reaches the model only inside a tool result.
    first_request = groq.requests[0]["messages"]
    assert not any("kubectl delete" in (m.get("content") or "") for m in first_request)
    assert "kubectl delete" in groq.tool_results(1)[0]["matches"][0]["text"]


def test_cli_without_key_exits_2(monkeypatch, capsys):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setattr("sys.argv", ["ci_triage_agent.py"])
    assert agent.main() == 2
    assert "GROQ_API_KEY" in capsys.readouterr().err


def test_cli_upstream_error_exits_1(groq, monkeypatch, capsys):
    groq.error(401, '{"error": "invalid key"}')
    monkeypatch.setattr("sys.argv", ["ci_triage_agent.py"])
    assert agent.main() == 1
    assert "HTTP 401" in capsys.readouterr().err
