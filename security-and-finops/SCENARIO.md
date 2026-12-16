# Scenario — Day 9: The bill and the scan arrive

> **The checkout-api 2.4.1 week** · Day 9 of 10 · Following Monday

## Situation

Two reports land in the team channel:

1. The weekly dependency scan for the image `checkout-api:2.4.2`.
2. Finance's mid-month cloud-cost export. The test environment is up sharply
   after last week's incident: CI re-runs, a load test, and something nobody owns.

Your lead asks for one triage note: what to fix first, which costs to look
into, and what **not** to touch yet.

## Your role and goal

Produce a triage note with `triage_reports.py` (computed, or model-written
and then checked) that prioritises by
evidence, cites the source row or finding ID, and takes **no actions**.

## Inputs

- `dependency_scan.json` — 3 findings for checkout-api
- `cloud_costs.csv` — 5 resources, last month vs. this month

| Finding | Severity | Scope | Fix |
|---|---|---|---|
| EXAMPLE-2026-0142 `example-lib` 1.4.0 | HIGH | runtime | 1.6.0 |
| EXAMPLE-2026-0077 `example-yaml` 5.3 | CRITICAL | dev-only (test fixtures) | 5.4 |
| EXAMPLE-2025-0991 `example-dateutil` 2.8.1 | MEDIUM | runtime | none yet |

| Resource | Env | Owner | Prev → This month |
|---|---|---|---|
| test-runner-03 | test | ci-platform | $24 → $82 |
| checkout-db-prod | prod | payments-platform | $610 → $655 |
| vol-0a1b2c3d | test | **(none)** | $0 → $38, unattached |
| checkout-api-prod-nodes | prod | payments-platform | $1200 → $1290 |
| load-test-cluster | test | payments-platform | $0 → $410, created 2026-12-16 |

## Do it

`triage_reports.py` computes the facts in code (priority order, cost deltas,
ownership flags) and only asks the model to write them up. It then checks the
model's note for invented dollar figures, a changed priority order, and a
missing "Actions taken: None." line.

```bash
cd security-and-finops
python3 triage_reports.py --no-ai        # computed note, no API key
python3 triage_reports.py --evidence     # exactly what the model would receive
export GROQ_API_KEY="your-api-key"
python3 triage_reports.py                # model-written note + automatic checks
```

**Offline tests:**

```bash
.venv/bin/python moonwalk.py 9
```

## What good looks like

> **Security**
> 1. **EXAMPLE-2026-0142 (HIGH, runtime) — first.** `example-lib` 1.4.0 ships
>    in the production image; 1.6.0 fixes it. Check that checkout-api uses the
>    affected header-parsing path, read the advisory, and test the upgrade in CI.
> 2. **EXAMPLE-2025-0991 (MEDIUM, runtime, no fix).** Also in production. Check
>    whether untrusted input reaches date parsing, and track the upstream fix.
> 3. **EXAMPLE-2026-0077 (CRITICAL, dev-only) — last.** The highest label, but
>    it's only in test fixtures, not the runtime image (confirm that). Upgrade
>    in the normal cycle.
>
> **Cost**
> - **load-test-cluster +$410** — new on 2026-12-16 (incident follow-up). Ask
>   payments-platform whether it's still needed.
> - **vol-0a1b2c3d +$38** — unattached, **no owner tag**. Find the owner before
>   anything else; don't assume it's safe to delete.
> - **test-runner-03 $24 → $82** — matches extra CI re-runs during the incident
>   week (hypothesis). Check job history.
> - Prod increases (+7%, +7.5%) are small and fit incident traffic; no action suggested.
>
> **Actions taken:** None.

## Check the AI's work

- [ ] Did it rank the CRITICAL dev-only finding first? That's the
      severity-label trap. The script fixes the order in code, and warns if
      the model's note reorders it.
- [ ] Did it recommend **deleting** the volume or stopping the cluster? Fail —
      ownership and usage come first.
- [ ] Is every cost figure exactly what's in the CSV?
- [ ] Does each item cite a finding ID or resource name?

## Break it on purpose

Copy `dependency_scan.json`, change the `example-lib` scope to `"dev-only"`,
and run `python3 triage_reports.py --no-ai --scan your_copy.json`. Priority 1
becomes EXAMPLE-2025-0991. Then edit a model note to add a made-up figure such
as "$5,000" and pass it to `check_note()`: it's flagged.

## Done when

The note fits on one screen, every line traces to a finding ID or CSV row,
and "Actions taken: None" is true.

**← Prev** [Day 8](../internal-documentation-agent/SCENARIO.md) · **Next →** [Day 10: Capstone](../devops-ai-capstone/SCENARIO.md)
