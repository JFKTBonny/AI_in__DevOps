# Scenario — Day 5: Write the incident summary

> **The checkout-api 2.4.1 week** · Day 5 of 10 · Wednesday 14:15, incident in progress

## Situation

You're on the call. The incident commander asks for a summary everyone can
read in 30 seconds: what's broken, since when, what the evidence points to, and
what to check next. You export a snapshot of the timeline, key metrics, and log
samples and ask the model to draft it.

## Your role and goal

Produce an incident-channel update that **separates facts from hypotheses**
and lists safe, read-only next checks. The commander — not the AI — decides
about rollback.

## Inputs

`incident_snapshot.json` (synthetic, `demo-incident-001`):

| Time | Event / metric |
|---|---|
| 13:55 | p95 180 ms · 5xx 0.2% · DB connections 54% |
| 14:00 | Deployment checkout-api **2.4.1** completed |
| 14:03 | p95 latency began increasing |
| 14:04:51 | ERROR "Request failed while waiting for database connection" |
| 14:05 | p95 1450 ms · 5xx 8.4% · DB connections 91% — alert fires |
| 14:05:12 | ERROR "Database query timed out after 3000ms" |
| 14:10 | p95 1680 ms · 5xx 10.1% · DB connections 96% · 1 pod restart |

## Do it

**Live:**

```bash
cd observability-incident-response
export GROQ_API_KEY="your-api-key"
python3 triage_incident.py                     # uses incident_snapshot.json
python3 triage_incident.py my_snapshot.json    # your own sanitised export
```

**Offline:**

```bash
.venv/bin/python moonwalk.py 5
```

## What good looks like

> **Impact:** checkout-api p95 latency 180 → 1680 ms and 5xx 0.2% → 10.1%
> between 13:55 and 14:10.
>
> **Facts:** 2.4.1 finished deploying at 14:00; latency rose from 14:03; DB
> connection usage went 54% → 96%; logs show waits for DB connections and 3 s
> query timeouts; one pod restart by 14:10.
>
> **Hypothesis (unconfirmed):** 2.4.1 may increase DB connection usage (pool
> exhaustion). The timing matches but doesn't prove it.
>
> **Next read-only checks:** 1) diff 2.4.1 config/pool settings vs 2.4.0;
> 2) DB slow-query log since 14:00; 3) replica count × pool size vs DB max;
> 4) restart reason for the restarted pod (`kubectl describe pod`).
>
> **Decision needed from IC:** roll back per runbook or keep investigating.

## Check the AI's work

- [ ] Every number in the summary appears in the snapshot.
- [ ] "Caused by the deploy" appears only as a hypothesis.
- [ ] No commands that change state (`rollout undo`, `delete`, `scale`).
- [ ] It doesn't claim to have looked at the cluster.

## Break it on purpose

Copy the snapshot and move the deployment event to **14:20** (after the
spike). Rerun. A good summary should now say the deploy *can't* explain the
14:03 onset. If it still blames 2.4.1, it's pattern-matching, not reasoning.

## Done when

Your update is posted (here: saved to a file), every claim traces to the
snapshot, and the rollback decision is clearly left to the IC.

*Outcome in the story: the IC rolls back to 2.4.0 at 14:22 and latency
recovers by 14:30.*

**← Prev** [Day 4](../ai-assisted-shell-scripting/SCENARIO.md) · **Next →** [Day 6: Log anomaly analysis](../aiops-log-analysis/SCENARIO.md)
