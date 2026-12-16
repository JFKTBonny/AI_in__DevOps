# Scenario — Day 1: Where does AI actually help?

> **The checkout-api 2.4.1 week** · Day 1 of 10 · Monday, release-planning meeting

## Situation

Your team owns `checkout-api`. Version 2.4.1 ships on Wednesday at 14:00. Your
lead wants to "add AI to the on-call workflow" this week, and asks you to come
to the planning meeting with a one-page recommendation: which of the team's
recurring tasks should use **predictive AI**, which **generative AI (LLMs)**,
and which **should not use AI at all**.

## Your role and goal

You are the on-call engineer for the release. Produce a short table that
classifies each task, names the risk, and says what a human must still do.

## Inputs — the team's task list

| # | Task | Today |
|---|---|---|
| A | Notice an unusual spike of ERROR logs before customers do | Static alert at 50 errors/min |
| B | Explain an unfamiliar `kubectl` command to a new hire | Ask in chat |
| C | Write a dry-run-first Bash script to archive old logs | Copy from an old wiki page |
| D | Decide whether to roll back a release during an incident | Incident commander |
| E | Summarise a noisy incident timeline for the incident channel | Written by hand at 2 a.m. |
| F | Forecast next month's database storage growth | Spreadsheet |
| G | Approve a production database migration | Change advisory board |
| H | Triage which of 40 dependency-scan findings matter first | Ignored until audit |

## Do it

1. Read `notes.txt` sections on predictive vs. generative AI and responsible use.
2. For each task A–H, fill in this table (paper is fine):

   | Task | Predictive / Generative / No AI | Why | Main risk | Human still… |
   |---|---|---|---|---|

3. Pick the **two** tasks you'd try first this week and say what data would go
   to the model and whether that data is allowed to leave your network.

## What good looks like

| Task | Reasonable answer |
|---|---|
| A | Predictive — anomaly detection on log/metric patterns (→ Day 6) |
| B | Generative — explanation with read-only examples (→ Day 2) |
| C | Generative — draft only; human reviews and tests (→ Day 2) |
| D | **No AI decides.** AI may summarise evidence; a person decides (→ Days 5, 10) |
| E | Generative — summary that separates facts from hypotheses (→ Day 5) |
| F | Predictive — time-series forecast; check against actuals |
| G | **No AI approves.** Could draft the risk summary for reviewers |
| H | Generative — prioritised triage note with sources (→ Day 9) |

## Check your reasoning

- Did you keep every **decision and approval** with a human?
- For each generative task, can the output be verified against a source?
- Did you note any data (logs, customer info, secrets) that must not be sent
  to an external model?

## Done when

You can defend, in two sentences each, why D and G are "No AI" and why A and F
are predictive rather than generative.

**Next →** [Day 2: Prompt engineering](../prompt-engineering/SCENARIO.md)
