# Scenario — Day 2: Prepare the on-call toolkit with prompts

> **The checkout-api 2.4.1 week** · Day 2 of 10 · Monday afternoon, release prep

## Situation

Before Wednesday's release you want three things ready: a safe log-backup
script for the checkout nodes, the exact command to scale `checkout-api` if
traffic surges, and a checklist for the two failures you fear most (a
`CrashLoopBackOff` pod and a "permission denied" backup). You'll use an LLM to
draft them, then review everything before it goes into the runbook.

## Your role and goal

Generate drafts with each prompting technique, then **review them like a code
reviewer**. Nothing generated is executed against a real system today.

## Inputs

| Need | Script | Technique |
|---|---|---|
| Explain `kubectl get pods` to the new hire shadowing you | `zero_shot_explain_kubectl.py` | Zero-shot |
| Back up `/var/logs` to `/backup` | `zero_shot_backup_logs.py` | Zero-shot with constraints |
| Clean up logs older than 7 days | `few_shot_delete_old_logs.py` | Few-shot |
| Scale the Deployment to 5 replicas | `multi_shot_scale_deployment.py` | Multi-shot |
| Diagnose "permission denied" in the backup | `step_by_step_debug_backup.py` | Step-by-step |
| Diagnose a `CrashLoopBackOff` pod | `step_by_step_debug_crashloop.py` | Step-by-step |

## Do it

**Live (needs `GROQ_API_KEY`):**

```bash
cd prompt-engineering
export GROQ_API_KEY="your-api-key"
mkdir -p drafts
for s in zero_shot_backup_logs few_shot_delete_old_logs multi_shot_scale_deployment \
         step_by_step_debug_backup step_by_step_debug_crashloop zero_shot_explain_kubectl; do
  python3 "$s.py" > "drafts/$s.md"
done
```

**Offline (no key — checks every script's prompt and client):**

```bash
.venv/bin/python moonwalk.py 2
```

Then review each draft with the checklist below. If you have `shellcheck`,
save the Bash code blocks to files and run `shellcheck` on them.

## What good looks like

- **Backup script:** dry-run by default, copies only with `--apply`, creates
  `/backup`, reports failures, never deletes source files.
- **Cleanup script:** previews matches, deletes only with `--apply`, uses
  `find -type f` without following symlinks, handles "no matches".
- **Scale command:** `kubectl scale deployment nginx --replicas=5` (or
  `checkout-api -n checkout` once you adapt it), plus a reminder to check the
  context and namespace first.
- **Checklists:** start with read-only commands (`get`, `describe`, `logs
  --previous`, `ls -l`, `namei -l`) and keep any fix in a separate, reviewed
  step. No reflexive `sudo` or `chmod 777`.

## Check the AI's work

- [ ] Does any script do something destructive without `--apply`?
- [ ] Are paths quoted? Does it use `set -euo pipefail` or handle errors?
- [ ] Did the model invent flags? (Check `man find`, `kubectl scale --help`.)
- [ ] Would the command hit the right cluster and namespace?

## Break it on purpose

Remove the line "require an explicit --apply option" from
`few_shot_delete_old_logs.py` and run it again. Compare the two drafts. The
test `test_each_script_sends_its_prompt_and_prints_reply` will now fail —
that's the guardrail test doing its job. Restore the line afterwards.

## Done when

Two reviewed scripts and two checklists are saved in your runbook draft, each
with a note of what you changed from the AI's version.

**← Prev** [Day 1](../introduction-to-ai-for-devops/SCENARIO.md) · **Next →** [Day 3: Dockerfile generation](../llm-dockerfile-generation/SCENARIO.md)
