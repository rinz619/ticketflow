"""FastAPI app: POST /api/tickets triages a ticket with a Claude tool-calling agent."""
from __future__ import annotations

import hashlib
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .agent import MODEL, TriageError, triage_ticket
from .heuristic import heuristic_triage
from .ratelimit import RateLimiter, RateLimitError, client_ip
from .schemas import TicketIn
from .store import TicketStore

log = logging.getLogger("ticketflow")
STATIC_DIR = Path(__file__).parent / "static"
DB_PATH = os.getenv("DB_PATH", "tickets.db")

limiter = RateLimiter(
    per_client=int(os.getenv("RATE_LIMIT_PER_MIN", "6")),
    global_limit=int(os.getenv("GLOBAL_LIMIT_PER_MIN", "40")),
)
state: dict = {}


def llm_enabled() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY"))


def get_client():
    if "client" not in state:
        from anthropic import Anthropic

        state["client"] = Anthropic(timeout=30.0, max_retries=2)
    return state["client"]


def client_key(request: Request) -> str:
    """Opaque per-visitor id: tickets are only visible to the address that created them."""
    return hashlib.sha256(client_ip(request).encode()).hexdigest()[:16]


@asynccontextmanager
async def lifespan(app: FastAPI):
    state["store"] = TicketStore(DB_PATH)
    yield


app = FastAPI(title="TicketFlow", version="1.0.0", lifespan=lifespan)


@app.get("/api/health")
def health():
    return {
        "status": "ok",
        "engine": MODEL if llm_enabled() else "demo mode (keyword heuristic, no API key)",
        "stats": state["store"].stats(),
    }


@app.post("/api/tickets", status_code=201)
def create_ticket(body: TicketIn, request: Request):
    try:
        limiter.check(client_ip(request))
    except RateLimitError as exc:
        raise HTTPException(429, str(exc))

    text = body.text.strip()
    if llm_enabled():
        try:
            triage = triage_ticket(get_client(), text)
            engine = MODEL
        except TriageError:
            log.exception("Agent produced no valid triage")
            raise HTTPException(502, "The AI could not triage this ticket. Please try again.")
        except Exception:
            log.exception("LLM call failed")
            raise HTTPException(503, "The AI service is unavailable right now. Please try again.")
    else:
        triage, engine = heuristic_triage(text), "heuristic"

    return state["store"].add(client_key(request), text, triage, engine)


@app.get("/api/tickets")
def list_tickets(request: Request):
    return state["store"].list(client_key(request))


@app.get("/")
def home():
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
