# TicketFlow: Support-Ticket Triage Agent with Claude

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Claude](https://img.shields.io/badge/LLM-Claude%20tool%20use-d97757)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)
[![CI](https://github.com/rinz619/ticketflow/actions/workflows/ci.yml/badge.svg)](https://github.com/rinz619/ticketflow/actions/workflows/ci.yml)

TicketFlow is an AI agent that reads a customer support ticket, **looks up the real order with a tool**, and returns **validated structured data**: category, priority, sentiment, a summary and a draft reply for the support agent. Results are stored in SQLite.

**Live demo:** _add your deployed URL here_

## Why this project

Most LLM demos stop at chat. TicketFlow shows the parts that production LLM features need:

- **Tool use (agent loop).** Claude decides when to call `lookup_order`, receives the result, and then calls `submit_triage`.
- **Structured output you can trust.** The final answer is a tool call whose input schema is generated from a Pydantic model, and it is re-validated server-side. Invalid output is rejected, not stored.
- **Bounded behaviour.** The loop has a step limit, the model is forced to use tools every turn, and tool errors are returned to the model instead of crashing the request.
- **Testable without an API key.** The Anthropic client is injected, so the agent loop is unit-tested with a scripted fake client.
- **Safe to run publicly.** Rate limiting per client and globally, spoof-resistant client IP handling, per-visitor ticket isolation, untrusted-input prompt framing, generic error messages and a no-key demo mode.

## How it works

```mermaid
flowchart LR
    UI[Browser UI] -- ticket text --> API[FastAPI POST /api/tickets]
    API --> RL{Rate limit}
    RL --> AG[Agent loop]
    AG <-- tool calls --> T1[lookup_order]
    AG -- submit_triage --> V[Pydantic validation]
    V --> DB[(SQLite)]
    DB --> API
    API --> UI
```

1. The ticket is wrapped in `<ticket>` tags and sent to Claude with two tools.
2. If the ticket mentions an order id, Claude calls `lookup_order` and gets real data back (status, carrier, ETA, refund state).
3. Claude calls `submit_triage` with the final result.
4. The server validates it against the `Triage` model, stores it, and returns it.

Without an `ANTHROPIC_API_KEY` the app runs in **demo mode** using a simple keyword heuristic, clearly labelled `engine: heuristic` in the UI and API, so the project always runs.

## Quick start

```bash
git clone https://github.com/rinz619/ticketflow.git
cd ticketflow
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt

export ANTHROPIC_API_KEY=sk-ant-...   # optional
uvicorn app.main:app --reload         # open http://localhost:8000
```

Docker:

```bash
docker build -t ticketflow .
docker run -p 7860:7860 -e ANTHROPIC_API_KEY=sk-ant-... ticketflow
```

## API

`POST /api/tickets` with `{"text": "..."}` (10 to 2000 characters) returns `201`:

```json
{
  "id": 1,
  "created_at": "2026-12-09T08:30:00+00:00",
  "text": "Hi, my order ORD-1001 is late...",
  "category": "shipping",
  "priority": "high",
  "sentiment": "negative",
  "summary": "Customer asks about a late order that is in transit.",
  "suggested_reply": "Sorry for the delay. Your order ships with Aramex and is due on 12 Dec...",
  "engine": "claude-sonnet-5-5"
}
```

`GET /api/tickets` lists the caller's recent tickets. `GET /api/health` returns the engine in use and aggregate counts (never ticket text).

Errors: `422` invalid input, `429` rate limited, `502` the model returned no valid triage, `503` the AI service is unavailable.

## Configuration

| Variable | Default | Description |
|---|---|---|
| `ANTHROPIC_API_KEY` | none | Enables the Claude agent. Without it, demo mode is used. |
| `CLAUDE_MODEL` | `claude-sonnet-5-5` | Model for the agent. |
| `RATE_LIMIT_PER_MIN` | `6` | Requests per client per minute. |
| `GLOBAL_LIMIT_PER_MIN` | `40` | Total requests per minute (caps API spend). |
| `DB_PATH` | `tickets.db` | SQLite file location. |
| `ORDERS_PATH` | `data/orders.json` | Sample order data used by the lookup tool. |

## Tests

```bash
pytest -q
```

19 tests cover the agent loop (tool round trip, unknown order, invalid output, step limit, unknown tool, forced tool use), schema validation, the heuristic, rate limiting, per-client data isolation and the HTTP API, including a check that a forged `X-Forwarded-For` header cannot bypass the limit. None of them need network access or an API key.

## Project structure

```
app/
  agent.py       tool-calling loop, step limit, validation
  tools.py       tool definitions and implementations
  schemas.py     Pydantic models (also the tool JSON schema)
  heuristic.py   no-key demo mode
  store.py       SQLite persistence, per-client isolation
  ratelimit.py   sliding-window limiter, client IP handling
  main.py        FastAPI routes
  static/        single-page UI
data/orders.json sample orders
tests/           unit and API tests
```

## Limitations

- Orders come from a JSON file; a real system would call an order service or database.
- Tickets are tied to the visitor's IP address, which is fine for a demo but not real authentication.
- SQLite on a free host may be wiped on restart or redeploy.
- Rate limiting is in-process and not shared across multiple instances.
- Triage quality has not been formally evaluated; a labelled test set would be the next step.

## Roadmap

- Labelled evaluation set measuring category and priority accuracy
- More tools (refund policy lookup, customer history)
- Authentication and per-agent queues
- Webhook or email intake

## Author

Built by **Rinshad**, a Python backend developer (Django, DRF, FastAPI) based in Dubai. [GitHub: @rinz619](https://github.com/rinz619)
