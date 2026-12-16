---
title: checkout-api — Rollback Procedure
version: 3
last_reviewed: 2026-11-02
owner: payments-platform
access: all-engineering
---

# checkout-api — Rollback Procedure

## When to roll back
Roll back when a release correlates with an SLO breach (p95 latency above
800 ms or HTTP 5xx above 2% for 5 minutes) and the incident commander agrees.

## Rollback
1. Announce the rollback in the incident channel.
2. Confirm the active context and namespace: `kubectl config current-context`
   and namespace `checkout`.
3. Inspect history: `kubectl rollout history deployment/checkout-api -n checkout`.
4. Roll back to the previous revision:
   `kubectl rollout undo deployment/checkout-api -n checkout`.
5. Watch: `kubectl rollout status deployment/checkout-api -n checkout`.

## Verify
- `/healthz` returns 200 on all pods.
- p95 latency and 5xx rate return below SLO within 10 minutes.
- Database connection usage drops below 70%.

## Do not
- Do not delete pods or scale to zero as a rollback method.
- Do not roll back database migrations without the database on-call.
