---
title: checkout-api — Database Connection Pool Troubleshooting
version: 2
last_reviewed: 2026-09-18
owner: payments-platform
access: all-engineering
---

# Database Connection Pool Troubleshooting

## Symptoms
- Logs: "Request failed while waiting for database connection".
- Logs: "Database query timed out after 3000ms".
- Metric `database_connections_percent` above 90%.

## Read-only checks
1. Compare pool usage with the deployment timeline.
2. Check whether the new release changed `DB_POOL_SIZE` or query patterns
   (release notes, config diff).
3. Check database slow-query logs for new statements since the release.
4. Check pod count: more replicas × pool size can exceed the database limit
   (max 200 connections).

## Known cause (2025-06)
Release 2.1.0 opened a connection per request in the coupon path. Fixed in
2.1.1 by reusing the pooled session.
