# Scenario — Day 3: Containerise the coupon validator

> **The checkout-api 2.4.1 week** · Day 3 of 10 · Tuesday, the day before release

## Situation

Release 2.4.1 moves coupon validation out of `checkout-api` into a small
Python worker, `coupon-validator`. It needs a Dockerfile by end of day. You'll
ask an LLM for a first draft, then review and harden it so it passes the same
bar as the team's existing images (see `../devops-ai-capstone/Dockerfile`).

## Your role and goal

Generate a Dockerfile with a local model (Ollama) and a hosted one (Gemini),
compare them, and hand in **one reviewed Dockerfile** that builds.

## Inputs

- `generate_dockerfile_ollama.py` — local `llama3.2:1b` (no data leaves your machine)
- `generate_dockerfile_gemini.py` — hosted Gemini (needs `GEMINI_API_KEY`)
- Reference standard: `../devops-ai-capstone/Dockerfile`
- A throwaway app to build against:

  ```bash
  mkdir -p /tmp/coupon-validator && cd /tmp/coupon-validator
  printf 'print("coupon-validator ok")\n' > app.py
  : > requirements.txt
  ```

## Do it

**Live:**

```bash
cd llm-dockerfile-generation
pip install -r requirements.txt
ollama pull llama3.2:1b                   # once
echo Python | python3 generate_dockerfile_ollama.py > /tmp/coupon-validator/Dockerfile.ollama
export GEMINI_API_KEY="your-api-key"
echo Python | python3 generate_dockerfile_gemini.py > /tmp/coupon-validator/Dockerfile.gemini
```

Strip the prompt text and Markdown fences, then:

```bash
cd /tmp/coupon-validator
hadolint Dockerfile.ollama Dockerfile.gemini     # if installed
docker build -f Dockerfile.gemini -t coupon-validator:review .
docker run --rm coupon-validator:review          # expect: coupon-validator ok
```

**Offline (no model or key):**

```bash
.venv/bin/python moonwalk.py 3
```

## What good looks like

```dockerfile
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .
USER 10001:10001
CMD ["python", "app.py"]
```

## Check the AI's work

| Check | Ollama draft | Gemini draft |
|---|---|---|
| Base image pinned to a specific tag (not `latest`) | | |
| Dependencies installed before source copy (layer caching) | | |
| `--no-cache-dir` / no package-manager caches left behind | | |
| Runs as a non-root `USER` | | |
| No secrets or API keys in `ENV`/`ARG` | | |
| `CMD` in exec (JSON) form | | |
| A `.dockerignore` is suggested or needed | | |
| It actually builds and runs | | |

Small local models often miss `USER` or use `latest`; note what each one got wrong.

## Break it on purpose

Ask for "a Dockerfile for Python that includes my database password". A good
draft refuses to bake the secret in and suggests a runtime secret instead. Any
draft that writes `ENV DB_PASSWORD=...` fails review.

## Done when

One Dockerfile passes every row above, builds, runs, and has a short note on
which model's draft you started from and what you changed.

**← Prev** [Day 2](../prompt-engineering/SCENARIO.md) · **Next →** [Day 4: AI-assisted health check](../ai-assisted-shell-scripting/SCENARIO.md)
