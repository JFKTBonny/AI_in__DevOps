"""Day 6 - AIOps log analysis (no LLM; pandas + Isolation Forest).

Both scripts are top-level code that read ./system_logs.txt, so each test
copies a log into a temp dir and runs the script there as a subprocess.
"""

import shutil
import subprocess
import sys

import pytest

from conftest import REPO

pytest.importorskip("pandas")
pytest.importorskip("sklearn")

CHAPTER = REPO / "aiops-log-analysis"


def run_script(name, log_source, tmp_path):
    shutil.copy(log_source, tmp_path / "system_logs.txt")
    result = subprocess.run(
        [sys.executable, str(CHAPTER / name)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout


def test_threshold_detector_flags_the_14_04_error_spike(tmp_path):
    out = run_script("simple_log_analysis.py", CHAPTER / "checkout_incident_logs.txt", tmp_path)
    alerts = [line for line in out.splitlines() if "Anomaly detected" in line]
    assert alerts == ["🚨 Anomaly detected! 5 ERROR logs in 30 seconds at 2026-12-16 14:04:30"]


def test_threshold_detector_stays_quiet_below_threshold(tmp_path):
    calm = tmp_path / "calm.txt"
    calm.write_text(
        "2026-12-16 14:00:01 ERROR one\n"
        "2026-12-16 14:00:02 ERROR two\n"
        "2026-12-16 14:00:03 ERROR three\n"  # exactly threshold, not above
        "2026-12-16 14:00:40 INFO fine\n"
    )
    out = run_script("simple_log_analysis.py", calm, tmp_path)
    assert "Anomaly detected" not in out


def test_isolation_forest_flags_the_rare_events(tmp_path):
    out = run_script("aiops_log_analysis.py", CHAPTER / "checkout_incident_logs.txt", tmp_path)
    assert "Detected Anomalies" in out
    # The single CRITICAL line is the most isolated point in the scenario.
    assert "CRITICAL" in out


@pytest.mark.parametrize("script", ["simple_log_analysis.py", "aiops_log_analysis.py"])
def test_both_scripts_run_on_the_chapter_sample(script, tmp_path):
    out = run_script(script, CHAPTER / "system_logs.txt", tmp_path)
    assert out.strip()


def test_isolation_forest_skips_unknown_levels(tmp_path):
    log = tmp_path / "mixed.txt"
    lines = [f"2026-12-16 14:00:{i:02d} INFO ok" for i in range(20)]
    lines.append("2026-12-16 14:00:30 DEBUG not in the level map")
    log.write_text("\n".join(lines) + "\n")
    out = run_script("aiops_log_analysis.py", log, tmp_path)
    assert "DEBUG" not in out
