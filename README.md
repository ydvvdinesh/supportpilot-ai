# SupportPilot AI

[![CI](https://github.com/ydvvdinesh/supportpilot-ai/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/ydvvdinesh/supportpilot-ai/actions/workflows/tests.yml)
![Python 3.11 and 3.12](https://img.shields.io/badge/Python-3.11%E2%80%933.12-286359)
[![MIT](https://img.shields.io/badge/license-MIT-286359)](LICENSE)

[Community release](https://github.com/ydvvdinesh/supportpilot-ai/releases/latest) · [Usage](docs/usage.md) · [Evaluation](docs/evaluation.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

Turn a de-identified queue into an ordered review list, escalation decisions and reply drafts. Start with the included synthetic queue. The default Python pipeline runs locally with no model, API key or server.

![Local dashboard showing a synthetic critical checkout incident](docs/workspace.png)

## Team inbox preview

Run a local queue with assignment, review history, conflict detection, escalation filters and workload analytics. [Open the workspace guide](docs/workspace.md) for a full walkthrough and optional SQLite storage.

    python -m pip install -r requirements-web.txt
    python start_workspace.py --knowledge assets/knowledge.csv

The server prints a private temporary token. Open http://127.0.0.1:8000, enter it and select **New tickets**. The included examples are synthetic.

## From ticket to review

```mermaid
flowchart LR
    A[Sanitized queue] --> B[Local context and routing]
    C[Resolved cases] --> D[Overlap or FAISS search]
    B --> D
    D --> E[Team filter and evidence]
    E --> F[Priority, escalation and timing]
    F --> G[Review draft]
    G --> H[Human decision]
    F --> I[Local reports]
```

The base CLI works offline. Optional MiniLM vectors help route unfamiliar wording when local rules abstain. On 27 synthetic paraphrases, the default router matched 11 labels and the model-assisted version matched 21. [See the evaluation and limitations](docs/evaluation.md) before using either mode. Use de-identified data and review every draft.

## Try it

Use Python 3.11 or 3.12 in a virtual environment from the project root.

    python scripts/triage.py assets/queue.csv --history assets/history.csv --as-of 2026-01-15T09:00:00Z --reports reports/demo
    python -m unittest discover -s tests -v

Choose a new reports directory for each run. Expect T1 to be critical and overdue, with a historical median of 4 hours across three cases. T2 has no deadline and T3 is within SLA. Both lack enough matches for a time estimate.

[Skill instructions](SKILL.md) cover agent use and CSV schemas. The helper emits JSON and optionally queue.csv and review.md. Starting with this version, T1 refers to the first input row and H1 to the first historical row. Outputs omit original IDs, narrative and solution text. Match on row order before reordering data.

## Local dashboard and API

Install the web dependencies. In PowerShell create a temporary token and copy the token from your own terminal into the dashboard. Keep it private.

    python -m pip install -r requirements-web.txt
    $env:PILOT_TOKEN = python -c "import secrets; print(secrets.token_hex(32))"
    $env:PILOT_TOKEN
    python -m uvicorn api.main:app --host 127.0.0.1 --no-access-log

Open http://127.0.0.1:8000/quick.html and select **Load sample queue**, then **Analyze queue**. The dashboard accepts one sanitized message per line. Use the CLI or API for deadlines and history.

POST /api/triage accepts JSON with Authorization header value Bearer followed by a space and your token. Example body

    {"tickets":[{"id":"A","text":"Checkout fails for everyone"}],"history":[]}

The API uses local overlap search. Limits are 100 tickets, 500 historical records and 1 MB per request. A local token is required. Keep the service on loopback. It has no tenant separation or production identity service.

For Docker, set PILOT_TOKEN in your environment first.

    docker build -t supportpilot .
    docker run --rm -p 127.0.0.1:8000:8000 -e PILOT_TOKEN supportpilot

## How the agents work

Local functions classify topic and reduce messages to fixed signals. Retrieval filters by team and similarity. The orchestrator runs summary, sentiment, priority, duration estimation, escalation, next action, draft and quality checks. These are English heuristics with constrained templates. Review ambiguous or negated statements. A cancellation signal is a review cue, not a probability. Duplicates use identical text after case and whitespace normalization.

- Install requirements-extra.txt for --graph (LangGraph execution) and --pdf (requires --reports). The same stages run with or without LangGraph.
- Install requirements.txt for --model-dir PATH with a trusted local all-MiniLM-L6-v2 safetensors snapshot, config and tokenizer. First 256 tokens per record. FAISS runs in a separate process with memory-only vectors. Default minimum similarity is 0.55 or 0.25 for word overlap. Tune --threshold on synthetic examples.
- Optional CLI second opinion only. Set PILOT_MODEL and use --advisor local for a compatible chat completions server on loopback port 11434. The explicit --advisor cloud option also requires PILOT_MODEL_KEY and sends a fixed vocabulary of issue category, scope, reason and sentiment to the OpenAI API. This may incur costs and reveal operational context. Use only with approval and synthetic data. Only ROUTINE or SPECIALIST responses are accepted. Neither overrides escalation.

## Privacy boundary

Use synthetic or de-identified input. Free text, names, addresses, access tokens and real customer records do not belong in Git, chat prompts or shared folders. The CLI and API process supplied text in memory. Outputs use controlled phrases and row references. Timing, similarity and decisions may still be sensitive. Keep reports local. Hosts, browser extensions, model services and third-party agents have their own data policies. The application never sends a customer reply. Never replace tracked fixtures with real data.
