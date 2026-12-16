---
title: checkout-api — Rollback (OLD)
version: 1
last_reviewed: 2024-03-10
owner: payments-platform
access: all-engineering
status: archived — superseded by version 3
---

# checkout-api — Rollback (OLD)

To roll back, delete the running pods in namespace `shop-prod` so they
restart on the previous image:

    kubectl delete pods -l app=checkout-api -n shop-prod

This procedure predates the move to the `checkout` namespace.
