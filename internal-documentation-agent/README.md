# Internal Documentation Agent

A minimal, read-only documentation assistant built with retrieval-augmented
generation (RAG). See `notes.txt` for the concepts and `SCENARIO.md` for the
hands-on exercise.

## Files

| File | Purpose |
|---|---|
| `doc_agent.py` | Load docs → filter by access and freshness → keyword retrieval → Groq answer with citations |
| `docs/` | Five synthetic internal docs, including an archived runbook, a restricted doc, and a prompt-injection sample |
| `eval_questions.md` | Six questions with expected answers and required citations |

## Run

Python 3.9+ standard library only.

```bash
python3 doc_agent.py --retrieve-only "How do I roll back checkout-api?"   # no API key
export GROQ_API_KEY="your-api-key"
python3 doc_agent.py "How do I roll back checkout-api?"
python3 doc_agent.py --groups sre-leads "Who is the database on-call?"
```

## Design choices

- **Access and freshness are enforced before retrieval**, so restricted or
  archived text never reaches the model.
- **Passages are fenced as data**, and passages that look like instructions to
  an AI are labelled as untrusted.
- **No match means no model call**: the answer is "Not found in approved docs."
- **Citations are checked**: an answer that cites no retrieved document gets a
  warning.

## Limitations

Keyword retrieval is deliberately simple; a production system would use a
search or vector index, real identity integration, and document lifecycle
management. Answers are advisory; verify against the source document.
