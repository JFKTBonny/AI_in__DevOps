# AI for DevOps Security and FinOps

Triage a dependency scan and a cloud-cost export into one short, read-only
note. See `notes.txt` for the concepts and `SCENARIO.md` for the exercise.

## Files

| File | Purpose |
|---|---|
| `triage_reports.py` | Computes priorities and cost flags, asks Groq to write the note, checks the note |
| `dependency_scan.json` | Synthetic scan: 3 findings for `checkout-api:2.4.2` |
| `cloud_costs.csv` | Synthetic cost export: 5 resources, previous vs. current month |

## Run

Python 3.9+ standard library only.

```bash
python3 triage_reports.py --no-ai      # computed note, no API key
python3 triage_reports.py --evidence   # the JSON the model receives
export GROQ_API_KEY="your-api-key"
python3 triage_reports.py              # model-written note + checks
python3 triage_reports.py --scan my_scan.json --costs my_costs.csv
```

## Design choices

- **Facts are computed in code.** Findings are ranked runtime-first, then by
  severity, then by whether a fix exists, so a CRITICAL label in dev-only
  tooling does not outrank a production issue. Cost rows are flagged for
  missing owner, unattached, new this month, or a rise of 50% or more.
- **The model only writes the note**, and is told to keep the given order and
  recommend read-only checks only.
- **The note is checked**: dollar figures not in the data, a reordered
  priority list, or a missing "Actions taken: None." line produce warnings.

## Limitations

The ranking rule is a starting point, not a risk assessment: confirm
exploitability with the advisory and your service context. A cost flag does
not mean a resource is idle or safe to remove.
