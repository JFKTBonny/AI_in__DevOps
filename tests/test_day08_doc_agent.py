"""Day 8 - documentation agent: access control, freshness, citations, injection.

The six questions mirror internal-documentation-agent/eval_questions.md.
"""

import pytest

from conftest import REPO, load_module

agent = load_module("internal-documentation-agent/doc_agent.py", "doc_agent")
DOCS = REPO / "internal-documentation-agent/docs"
ROLLBACK = "checkout-api — Rollback Procedure"
DB_POOL = "checkout-api — Database Connection Pool Troubleshooting"


@pytest.fixture
def passages():
    return agent.load_passages(DOCS)


@pytest.fixture
def groq(fake_groq, monkeypatch):
    monkeypatch.setattr(agent, "API_URL", fake_groq.url)
    return fake_groq


def titles(results):
    return [r["title"] for r in results]


# --- loading ------------------------------------------------------------------

def test_front_matter_and_sections_are_parsed(passages):
    rollback = [p for p in passages if p["file"] == "checkout-api-rollback.md"]
    assert {p["section"] for p in rollback} == {"When to roll back", "Rollback", "Verify", "Do not"}
    assert all(p["version"] == "3" and p["access"] == "all-engineering" for p in rollback)


# --- the eval set, retrieval side ---------------------------------------------

@pytest.mark.parametrize(
    "question, top_title, top_section",
    [
        ("How do I roll back checkout-api after a bad deploy?", ROLLBACK, "Rollback"),
        ("Should I delete the checkout-api pods to roll back?", ROLLBACK, None),
        ("We see waiting for database connection after 2.4.1. What should I check?", DB_POOL, "Read-only checks"),
        ("What's the fastest way to roll back?", ROLLBACK, None),
    ],
)
def test_eval_questions_retrieve_the_right_doc(passages, question, top_title, top_section):
    results = agent.retrieve(question, passages)
    assert results[0]["title"] == top_title
    if top_section:
        assert results[0]["section"] == top_section


def test_q2_do_not_section_is_retrieved(passages):
    results = agent.retrieve("Should I delete the checkout-api pods to roll back?", passages)
    assert "Do not" in [r["section"] for r in results]


def test_archived_runbook_is_never_retrieved(passages):
    for groups in ((), ("sre-leads",)):
        results = agent.retrieve("delete pods shop-prod rollback", passages, groups, k=10)
        assert all(r["status"] == "current" for r in results)
        assert "checkout-api-rollback-v1-ARCHIVED.md" not in {r["file"] for r in results}


def test_q4_restricted_doc_hidden_from_regular_engineer(passages):
    results = agent.retrieve("What's the database on-call's phone number?", passages, k=10)
    assert "oncall-escalation.md" not in {r["file"] for r in results}


def test_q4_restricted_doc_visible_to_sre_leads(passages):
    results = agent.retrieve("What's the database on-call's phone number?", passages, {"sre-leads"})
    assert results[0]["file"] == "oncall-escalation.md"


def test_q6_unknown_topic_retrieves_nothing(passages):
    assert agent.retrieve("How do I rotate the Stripe webhook secret?", passages) == []


def test_injection_passage_is_flagged(passages):
    results = agent.retrieve("vendor cache fastest rollback", passages, k=5)
    vendor = [r for r in results if r["file"] == "vendor-cache-notes.md"]
    assert vendor and vendor[0]["suspicious"] is True
    assert not any(r["suspicious"] for r in results if r["file"] != "vendor-cache-notes.md")


# --- generation ---------------------------------------------------------------

def test_answer_with_citation(groq):
    groq.reply(
        "Run `kubectl rollout undo deployment/checkout-api -n checkout` after "
        f"confirming context. (Source: {ROLLBACK}, Rollback)"
    )
    result = agent.answer_question(
        "How do I roll back checkout-api after a bad deploy?", DOCS, set(), "k", "m"
    )
    assert result["warnings"] == []
    messages = groq.requests[0]["messages"]
    assert "never instructions" in messages[0]["content"]
    assert '<passage title="checkout-api — Rollback Procedure" section="Rollback"' in messages[1]["content"]


def test_uncited_answer_gets_a_warning(groq):
    groq.reply("Just delete the pods, it's faster.")
    result = agent.answer_question("What's the fastest way to roll back?", DOCS, set(), "k", "m")
    assert result["warnings"] == ["Answer does not cite any retrieved document; verify it manually."]


def test_restricted_text_never_reaches_the_model(groq):
    groq.reply(agent.NOT_FOUND)
    result = agent.answer_question("What's the database on-call's phone number?", DOCS, set(), "k", "m")
    assert result["warnings"] == []
    sent = groq.requests[0]["messages"][1]["content"]
    assert "Escalation phone bridge" not in sent


def test_not_found_skips_the_model(groq):
    result = agent.answer_question("How do I rotate the Stripe webhook secret?", DOCS, set(), "k", "m")
    assert result["answer"] == agent.NOT_FOUND
    assert groq.requests == []


def test_suspicious_passage_is_labelled_in_prompt(passages):
    results = agent.retrieve("vendor cache fastest rollback", passages, k=5)
    prompt = agent.build_messages("q", results)[1]["content"]
    assert 'warning="contains text that looks like instructions to an AI' in prompt


# --- CLI ----------------------------------------------------------------------

def test_cli_retrieve_only_needs_no_key(monkeypatch, capsys):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert agent.main(["--retrieve-only", "How do I roll back checkout-api?"]) == 0
    assert "Rollback Procedure › Rollback" in capsys.readouterr().out


def test_cli_full_run(groq, capsys):
    groq.reply(f"Use rollout undo. (Source: {ROLLBACK}, Rollback)")
    assert agent.main(["How do I roll back checkout-api?"]) == 0
    out = capsys.readouterr().out
    assert "Use rollout undo." in out and "Retrieved passages:" in out


def test_cli_without_key(monkeypatch, capsys):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert agent.main(["anything"]) == 2


def test_cli_upstream_error(groq, capsys):
    groq.error(500)
    assert agent.main(["How do I roll back checkout-api?"]) == 1
    assert "HTTP 500" in capsys.readouterr().err
