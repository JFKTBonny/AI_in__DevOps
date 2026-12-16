# Scenario — Day 6: Could we have caught it sooner?

> **The checkout-api 2.4.1 week** · Day 6 of 10 · Thursday morning, post-incident

## Situation

The latency alert fired at 14:05, but the postmortem wants to know whether
the logs showed trouble earlier, and whether an anomaly detector would beat
the static "50 errors/min" alert. You have the checkout-api logs from 13:59 to
14:14. No LLM today — this is classic AIOps with pandas and scikit-learn.

## Your role and goal

Run both detectors on the incident logs and answer: **when** would each have
alerted, and **what** would each have flagged?

## Inputs

- `checkout_incident_logs.txt` — the incident window (21 lines, one deliberately malformed)
- `system_logs.txt` — 1,000-line general sample for comparison
- `simple_log_analysis.py` — counts ERRORs per 30 s window, alerts above 3
- `aiops_log_analysis.py` — Isolation Forest on (level score, message length)

Both scripts read `./system_logs.txt`, so point that name at the file you want.

## Do it

```bash
cd aiops-log-analysis
pip install pandas scikit-learn            # or: ../.venv/bin/pip install -r ../requirements-dev.txt

mkdir -p /tmp/day6 && cp checkout_incident_logs.txt /tmp/day6/system_logs.txt
(cd /tmp/day6 && python3 "$OLDPWD/simple_log_analysis.py")
(cd /tmp/day6 && python3 "$OLDPWD/aiops_log_analysis.py")
```

**Offline test of the same thing:**

```bash
.venv/bin/python moonwalk.py 6
```

## What good looks like

**Threshold detector:**

```
🚨 Anomaly detected! 5 ERROR logs in 30 seconds at 2026-12-16 14:04:30
```

→ It alerts on the 14:04:30 window — ~30 s before the 14:05 latency alert.
The 14:01 pool warning and 14:03 latency warning are *not* ERRORs, so it
ignores them.

**Isolation Forest:** flags 2 lines — the single `CRITICAL` (5xx threshold at
14:05:12) and, surprisingly, the INFO line `Deployment checkout-api version
2.4.1 completed`. Why? Its only features are level score and **message
length**, and that line is the longest. It ignores the five ERRORs because
they look alike. It has no sense of *time*, so it can't say "a burst is
happening"; it only says "these lines look unusual". (Accidentally flagging the
deploy line is a nice catch here, but by luck, not by design.)

**Malformed line:** `not a log line` is skipped by both scripts without crashing.

## Check your conclusions

- [ ] Did you note the threshold is `> 3`, so exactly 3 errors don't alert?
- [ ] Is the Isolation Forest's `contamination=0.1` forcing it to flag ~10% of
      lines whether or not they're bad? (Try `0.05` and `0.2`.)
- [ ] Why did the Isolation Forest skip all five ERRORs? (Hint: identical
      features.) What would make a burst stand out to it?
- [ ] Would either detector have caught the **14:01 WARNING** "pool at 80%"?
      What feature would you add so it could?

## Break it on purpose

Append five ERROR lines at `2026-12-16 14:20:0x` and rerun. The threshold
detector should report a second spike. Then delete three of them — no alert.
That's the threshold's blind spot below 4 errors.

## Done when

You can tell the postmortem: "A 30 s ERROR-rate rule would have alerted at
14:04:30. Isolation Forest highlights unusual lines but needs time-based
features to detect bursts." And you have one concrete feature proposal (for
example, warnings per minute or DB-pool %).

**← Prev** [Day 5](../observability-incident-response/SCENARIO.md) · **Next →** [Day 7: CI triage agent](../ai-agents-for-devops/SCENARIO.md)
