"""Day 9 - security scan + cloud cost triage."""

import json

import pytest

from conftest import REPO, load_module

triage = load_module("security-and-finops/triage_reports.py", "triage_reports")
SCAN = REPO / "security-and-finops/dependency_scan.json"
COSTS = REPO / "security-and-finops/cloud_costs.csv"


@pytest.fixture
def evidence():
    return triage.build_evidence(triage.load_scan(SCAN), triage.load_costs(COSTS))


@pytest.fixture
def groq(fake_groq, monkeypatch):
    monkeypatch.setattr(triage, "API_URL", fake_groq.url)
    return fake_groq


# --- deterministic analysis ---------------------------------------------------

def test_runtime_high_beats_dev_only_critical(evidence):
    order = [f["id"] for f in evidence["findings_in_priority_order"]]
    assert order == ["EXAMPLE-2026-0142", "EXAMPLE-2025-0991", "EXAMPLE-2026-0077"]


def test_priority_follows_scope_not_label(tmp_path):
    scan = json.loads(SCAN.read_text())
    for f in scan["findings"]:
        if f["id"] == "EXAMPLE-2026-0142":
            f["scope"] = "dev-only"
    path = tmp_path / "scan.json"
    path.write_text(json.dumps(scan))
    ev = triage.build_evidence(triage.load_scan(path), triage.load_costs(COSTS))
    assert ev["findings_in_priority_order"][0]["id"] == "EXAMPLE-2025-0991"


def test_cost_flags(evidence):
    costs = {c["resource"]: c for c in evidence["costs_in_review_order"]}
    assert costs["vol-0a1b2c3d"]["flags"] == ["no owner tag", "unattached", "new this month"]
    assert costs["load-test-cluster"]["flags"] == ["new this month"]
    assert costs["test-runner-03"]["delta_usd"] == 58
    assert costs["test-runner-03"]["pct_change"] == 241.7
    assert costs["checkout-db-prod"]["flags"] == []


def test_flagged_costs_listed_first(evidence):
    order = [c["resource"] for c in evidence["costs_in_review_order"]]
    assert order[:3] == ["load-test-cluster", "test-runner-03", "vol-0a1b2c3d"]


def test_deterministic_note(evidence):
    note = triage.deterministic_note(evidence)
    assert note.endswith(triage.ACTIONS_LINE)
    assert triage.check_note(note, evidence) == []


# --- input validation ---------------------------------------------------------

@pytest.mark.parametrize(
    "content, error",
    [
        ("nope", "not valid JSON"),
        ("{}", "'findings' array"),
        ('{"findings": [{"id": "X"}]}', "missing"),
        ('{"findings": [{"id": "X", "package": "p", "installed_version": "1", "severity": "SPICY", "scope": "runtime"}]}', "unknown severity"),
    ],
)
def test_bad_scan(tmp_path, content, error):
    path = tmp_path / "scan.json"
    path.write_text(content)
    with pytest.raises(RuntimeError, match=error):
        triage.load_scan(path)


def test_bad_costs(tmp_path):
    path = tmp_path / "c.csv"
    path.write_text("resource,environment\nx,test\n")
    with pytest.raises(RuntimeError, match="missing columns"):
        triage.load_costs(path)


# --- checking model output ----------------------------------------------------

def test_invented_dollar_figure_is_flagged(evidence):
    note = "EXAMPLE-2026-0142 first. EXAMPLE-2025-0991. EXAMPLE-2026-0077. Cluster cost $999. Actions taken: None."
    assert triage.check_note(note, evidence) == ["Dollar figure $999 is not in the cost data."]


def test_reordered_priorities_are_flagged(evidence):
    note = "EXAMPLE-2026-0077 first! EXAMPLE-2026-0142. EXAMPLE-2025-0991. Actions taken: None."
    assert "not in the computed priority order" in triage.check_note(note, evidence)[0]


def test_missing_actions_line_is_flagged(evidence):
    assert triage.check_note("All good.", evidence) == ["Note is missing 'Actions taken: None.'."]


# --- CLI ----------------------------------------------------------------------

def test_cli_no_ai(monkeypatch, capsys):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert triage.main(["--no-ai"]) == 0
    out = capsys.readouterr().out
    assert "1. EXAMPLE-2026-0142" in out and "vol-0a1b2c3d (test, unowned)" in out


def test_cli_evidence_json(capsys):
    assert triage.main(["--evidence"]) == 0
    assert json.loads(capsys.readouterr().out)["service"] == "checkout-api"


def test_cli_model_note_is_checked(groq, capsys):
    groq.reply("EXAMPLE-2026-0142 first. load-test-cluster went to $5,000.")
    assert triage.main([]) == 0
    out = capsys.readouterr().out
    assert "⚠ Dollar figure $5,000 is not in the cost data." in out
    assert "⚠ Note is missing" in out
    prompt = groq.requests[0]["messages"][0]["content"]
    assert '"findings_in_priority_order"' in prompt and "never recommend deleting" in prompt


def test_cli_without_key(monkeypatch, capsys):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert triage.main([]) == 2
