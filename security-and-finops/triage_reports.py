#!/usr/bin/env python3
"""Read-only triage of a dependency scan and a cloud-cost export.

The facts (priority order, cost deltas, ownership flags) are computed in code,
so the model cannot sort by severity label alone or invent numbers. The model
only turns those facts into a readable note. Afterwards every dollar figure in
the note is checked against the source data.

    python3 triage_reports.py --no-ai   # deterministic note, no API key
    python3 triage_reports.py           # model-written note (GROQ_API_KEY)
"""

import argparse
import csv
import json
import os
import re
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

API_URL = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_MODEL = "llama-3.3-70b-versatile"
HERE = Path(__file__).resolve().parent
SEVERITY_RANK = {"CRITICAL": 4, "HIGH": 3, "MEDIUM": 2, "LOW": 1}
FINDING_FIELDS = ("id", "package", "installed_version", "severity", "scope")
COST_FIELDS = (
    "resource", "environment", "owner_tag",
    "cost_prev_month_usd", "cost_this_month_usd", "status",
)
ACTIONS_LINE = "Actions taken: None."


# --- loading ------------------------------------------------------------------

def load_scan(path):
    try:
        scan = json.loads(Path(path).read_text(encoding="utf-8"))
    except OSError as error:
        raise RuntimeError(f"Could not read scan '{path}': {error}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError(f"Scan '{path}' is not valid JSON: {error}") from error
    findings = scan.get("findings") if isinstance(scan, dict) else None
    if not isinstance(findings, list):
        raise RuntimeError("Scan must be an object with a 'findings' array.")
    for finding in findings:
        missing = [f for f in FINDING_FIELDS if f not in finding]
        if missing:
            raise RuntimeError(f"Finding {finding.get('id', '?')} is missing {missing}.")
        if finding["severity"].upper() not in SEVERITY_RANK:
            raise RuntimeError(f"Finding {finding['id']} has unknown severity.")
    return scan


def load_costs(path):
    try:
        with open(path, newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
    except OSError as error:
        raise RuntimeError(f"Could not read costs '{path}': {error}") from error
    if not rows:
        raise RuntimeError("Cost export has no rows.")
    missing = [f for f in COST_FIELDS if f not in rows[0]]
    if missing:
        raise RuntimeError(f"Cost export is missing columns {missing}.")
    for row in rows:
        try:
            row["prev"] = float(row["cost_prev_month_usd"])
            row["this"] = float(row["cost_this_month_usd"])
        except ValueError as error:
            raise RuntimeError(f"Bad cost value for {row['resource']}.") from error
    return rows


# --- analysis (deterministic) -------------------------------------------------

def is_runtime(finding):
    return finding["scope"].strip().lower().startswith("runtime")


def prioritise_findings(findings):
    """Runtime before dev-only, then severity, then 'a fix exists'."""
    ranked = sorted(
        findings,
        key=lambda f: (
            not is_runtime(f),
            -SEVERITY_RANK[f["severity"].upper()],
            f.get("fixed_version") is None,
            f["id"],
        ),
    )
    out = []
    for rank, f in enumerate(ranked, start=1):
        reasons = ["ships in the runtime image" if is_runtime(f) else "dev/test scope only"]
        reasons.append(
            f"fix available: {f['fixed_version']}" if f.get("fixed_version") else "no fix yet"
        )
        out.append({"rank": rank, **f, "reasons": reasons})
    return out


def analyse_costs(rows, flag_increase_pct=50):
    out = []
    for row in rows:
        delta = row["this"] - row["prev"]
        pct = None if row["prev"] == 0 else round(100 * delta / row["prev"], 1)
        flags = []
        if not row["owner_tag"].strip():
            flags.append("no owner tag")
        if row["status"].strip().lower() == "available":
            flags.append("unattached")
        if row["prev"] == 0 and row["this"] > 0:
            flags.append("new this month")
        if pct is not None and pct >= flag_increase_pct:
            flags.append(f"up {pct:g}%")
        out.append(
            {
                "resource": row["resource"],
                "environment": row["environment"],
                "owner": row["owner_tag"].strip() or None,
                "prev_usd": row["prev"],
                "this_usd": row["this"],
                "delta_usd": delta,
                "pct_change": pct,
                "flags": flags,
                "notes": row.get("notes", ""),
            }
        )
    out.sort(key=lambda r: (not r["flags"], -r["delta_usd"]))
    return out


def build_evidence(scan, rows):
    return {
        "service": scan.get("service"),
        "image": scan.get("image"),
        "scanned_at": scan.get("scanned_at"),
        "findings_in_priority_order": prioritise_findings(scan["findings"]),
        "costs_in_review_order": analyse_costs(rows),
    }


def money(value):
    return f"${value:,.0f}"


def deterministic_note(evidence):
    lines = [f"Triage note — {evidence['service']} ({evidence['image']})", "", "Security"]
    for f in evidence["findings_in_priority_order"]:
        lines.append(
            f"  {f['rank']}. {f['id']} {f['package']} {f['installed_version']} "
            f"[{f['severity']}] — {'; '.join(f['reasons'])}."
        )
    lines += ["", "Cost (flagged items first)"]
    for c in evidence["costs_in_review_order"]:
        change = f"{money(c['prev_usd'])} → {money(c['this_usd'])}"
        flags = f" — {', '.join(c['flags'])}" if c["flags"] else ""
        owner = c["owner"] or "unowned"
        lines.append(f"  - {c['resource']} ({c['environment']}, {owner}): {change}{flags}")
    lines += [
        "",
        "Verify before acting: confirm affected code paths and advisories; find the",
        "owner and current usage before resizing or removing any resource.",
        "",
        ACTIONS_LINE,
    ]
    return "\n".join(lines)


# --- model --------------------------------------------------------------------

def ask_model(evidence, api_key, model):
    prompt = (
        "Write a short triage note for a DevOps engineer from the JSON evidence "
        "below. Keep the security priority order exactly as given and explain "
        "it using the 'reasons'. For costs, discuss flagged items first. "
        "Separate facts from hypotheses. Cite finding IDs and resource names. "
        "Use only dollar figures that appear in the evidence. Recommend only "
        "read-only verification steps; never recommend deleting, stopping, or "
        f"upgrading anything directly. End with the line: {ACTIONS_LINE}\n\n"
        + json.dumps(evidence, indent=2)
    )
    request = Request(
        API_URL,
        data=json.dumps(
            {"model": model, "temperature": 0.2,
             "messages": [{"role": "user", "content": prompt}]}
        ).encode("utf-8"),
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=60) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"Groq API returned HTTP {error.code}: {detail}") from error
    except URLError as error:
        raise RuntimeError(f"Could not reach the Groq API: {error.reason}") from error
    except json.JSONDecodeError as error:
        raise RuntimeError("Groq API returned an invalid JSON response.") from error
    try:
        content = result["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as error:
        raise RuntimeError("Groq API response did not contain assistant text.") from error
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError("Groq API returned an empty note.")
    return content.strip()


def check_note(note, evidence):
    """Flag invented dollar figures, a changed priority, or a missing actions line."""
    warnings = []
    known = set()
    for c in evidence["costs_in_review_order"]:
        for key in ("prev_usd", "this_usd", "delta_usd"):
            known.add(round(abs(c[key])))
    for raw in re.findall(r"\$\s?([\d,]+(?:\.\d+)?)", note):
        value = round(float(raw.replace(",", "")))
        if value not in known:
            warnings.append(f"Dollar figure ${raw} is not in the cost data.")
    ids = [f["id"] for f in evidence["findings_in_priority_order"]]
    positions = [note.find(i) for i in ids]
    if all(p >= 0 for p in positions) and positions != sorted(positions):
        warnings.append("Security findings are not in the computed priority order.")
    if ACTIONS_LINE.lower() not in note.lower():
        warnings.append(f"Note is missing '{ACTIONS_LINE}'.")
    return warnings


# --- CLI ----------------------------------------------------------------------

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--scan", type=Path, default=HERE / "dependency_scan.json")
    parser.add_argument("--costs", type=Path, default=HERE / "cloud_costs.csv")
    parser.add_argument("--no-ai", action="store_true", help="print the computed note only")
    parser.add_argument("--evidence", action="store_true", help="print the evidence JSON only")
    args = parser.parse_args(argv)

    try:
        evidence = build_evidence(load_scan(args.scan), load_costs(args.costs))
    except RuntimeError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    if args.evidence:
        print(json.dumps(evidence, indent=2))
        return 0
    if args.no_ai:
        print(deterministic_note(evidence))
        return 0

    api_key = os.environ.get("GROQ_API_KEY")
    if not api_key:
        print("Error: set GROQ_API_KEY (or use --no-ai).", file=sys.stderr)
        return 2
    try:
        note = ask_model(evidence, api_key, os.environ.get("GROQ_MODEL", DEFAULT_MODEL))
    except RuntimeError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1

    print(note)
    for warning in check_note(note, evidence):
        print(f"\n⚠ {warning}")
    print("\nVerify against the original scanner report and cost export before acting.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
