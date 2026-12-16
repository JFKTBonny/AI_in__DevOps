#!/usr/bin/env python3
"""Moonwalk the course: run every chapter's tests from Day 10 back to Day 2.

Each chapter folder also has a SCENARIO.md: one practical exercise per day.

    python moonwalk.py            # whole walk
    python moonwalk.py 7 5        # just those days
    python moonwalk.py -- -x -v   # extra pytest args after "--"

Everything runs offline against a fake Groq server (see tests/conftest.py).
"""

import subprocess
import sys

DAYS = [
    (10, "Capstone triage API", ["devops-ai-capstone/tests", "tests/test_day10_capstone.py"]),
    (9, "Security & FinOps triage", ["tests/test_day09_security_finops.py"]),
    (8, "Documentation agent (RAG)", ["tests/test_day08_doc_agent.py"]),
    (7, "CI triage agent", ["tests/test_day07_ci_agent.py"]),
    (6, "AIOps log analysis", ["tests/test_day06_log_analysis.py"]),
    (5, "Incident summary", ["tests/test_day05_incident_triage.py"]),
    (4, "AI health-check script", ["tests/test_day04_shell_health_check.py"]),
    (3, "Dockerfile generation", ["tests/test_day03_dockerfile_generation.py"]),
    (2, "Prompt engineering", ["tests/test_day02_prompt_engineering.py"]),
]
NOTES_ONLY = {1}  # concept chapter: see its SCENARIO.md


def main(argv):
    extra = argv[argv.index("--") + 1 :] if "--" in argv else []
    picked = {int(a) for a in argv if a.isdigit()}
    results = []
    for day, title, paths in DAYS:
        if picked and day not in picked:
            continue
        print(f"\n🌙 Day {day:>2} · {title}\n" + "─" * 50, flush=True)
        code = subprocess.call([sys.executable, "-m", "pytest", "-q", *paths, *extra])
        results.append((day, title, code))

    print("\n" + "═" * 50)
    for day, title, code in results:
        print(f"  Day {day:>2}  {'✅' if code == 0 else '❌'}  {title}")
    if not picked:
        print(f"  (Day {', '.join(map(str, sorted(NOTES_ONLY)))} is a hands-on scenario with no code to test)")
    return 0 if all(code == 0 for *_, code in results) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
