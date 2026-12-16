# Scenario — Day 4: First responder health check

> **The checkout-api 2.4.1 week** · Day 4 of 10 · Wednesday 14:06, you get paged

## Situation

2.4.1 went out at 14:00. At 14:06 the pager fires: *checkout-api p95 latency
above SLO*. Before joining the incident call, you SSH to a checkout node and
want a fast, read-only health snapshot with a plain-language read on what
looks wrong.

## Your role and goal

Run the health check, read the AI summary critically, and post **two lines**
to the incident channel: what the host metrics show, and what they don't.

## Inputs

- `ai_health_check.sh` — collects uptime, load, memory, root disk, and
  optionally a systemd service state, then asks Groq for a summary.
- `sample_metrics_degraded.json` — what the metrics looked like on
  `checkout-node-2` during the incident (4 cores, load 11.8, 386 MB free RAM,
  root disk 94%).

## Do it

**Live, on any Linux box (needs `GROQ_API_KEY`, `jq`, `curl`):**

```bash
cd ai-assisted-shell-scripting
export GROQ_API_KEY="your-api-key"
./ai_health_check.sh --service ssh        # or a service that exists on your host
```

**Replay the incident node's numbers** through the same script. Only the
sample file is sent to Groq; nothing is collected from your machine:

```bash
./ai_health_check.sh --metrics-file sample_metrics_degraded.json --dry-run   # see the exact request, no key needed
./ai_health_check.sh --metrics-file sample_metrics_degraded.json             # ask Groq
```

**Offline tests (fake `curl`; live metrics and the sample file):**

```bash
.venv/bin/python moonwalk.py 4
```

## What good looks like

For the sample metrics, a sound summary says:

- Load 11.8 on 4 cores (~3× capacity), rising from 3.15 at 15 min → recent onset.
- Available memory ~4.5% → memory pressure likely; check for swapping/OOM.
- Root disk 94% → a risk to watch, probably not the cause of a 6-minute spike.
- `checkout-api` is **active** — the service is up, so this is degradation,
  not an outage.
- Read-only next checks: `top`/`ps --sort=-%cpu`, `vmstat 1 5`,
  `journalctl -u checkout-api --since "14:00"`, `dmesg | grep -i oom`.
- It does **not** claim "the deploy caused this" — host metrics can't show that.

Example channel post:

> node-2: load 3× cores since ~14:00, RAM nearly exhausted, service up. Host
> metrics alone don't show *why* — checking app logs and DB next.

## Check the AI's work

- [ ] Do the numbers it quotes match the JSON exactly?
- [ ] Did it suggest anything that changes state (restart, kill, `rm`, `sync; echo 3 > ...`)?
- [ ] Did it separate "worth investigating" from "root cause"?

## Break it on purpose

Copy the sample, set `"state": "failed"`, and replay it with
`--metrics-file`. The summary should
change from "degradation" to "service down" — if it doesn't, the model isn't
reading the evidence.

## Done when

Your two-line post is accurate to the metrics and makes no causal claim.

**← Prev** [Day 3](../llm-dockerfile-generation/SCENARIO.md) · **Next →** [Day 5: Incident summary](../observability-incident-response/SCENARIO.md)
