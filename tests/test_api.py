"""End-to-end API tests in demo mode (no API key), using FastAPI's TestClient."""
import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(tmp_path, monkeypatch):
    for k in ("ANTHROPIC_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY", "LLM_PROVIDER"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("DB_PATH", str(tmp_path / "api.db"))
    monkeypatch.setenv("RATE_LIMIT_PER_MIN", "3")
    import app.main as main

    main = importlib.reload(main)  # re-read env-driven settings
    with TestClient(main.app) as c:
        yield c


def test_health_reports_demo_mode(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok" and "demo mode" in body["engine"]


def test_create_and_list_ticket(client):
    r = client.post("/api/tickets", json={"text": "I was charged twice, please fix immediately"})
    assert r.status_code == 201
    ticket = r.json()
    assert ticket["priority"] == "urgent" and ticket["engine"] == "heuristic"
    assert "client_id" not in ticket
    assert [t["id"] for t in client.get("/api/tickets").json()] == [ticket["id"]]


def test_rejects_short_and_oversized_text(client):
    assert client.post("/api/tickets", json={"text": "short"}).status_code == 422
    assert client.post("/api/tickets", json={"text": "x" * 2001}).status_code == 422


def test_rate_limit_returns_429(client):
    for _ in range(3):
        assert client.post("/api/tickets", json={"text": "Where is my order please?"}).status_code == 201
    assert client.post("/api/tickets", json={"text": "Where is my order please?"}).status_code == 429


def test_forged_forwarded_header_does_not_bypass_limit(client):
    for i in range(3):  # attacker rotates the FIRST (forgeable) entry; proxy-added last entry is constant
        h = {"X-Forwarded-For": f"9.9.9.{i}, 1.2.3.4"}
        assert client.post("/api/tickets", json={"text": "Where is my order please?"}, headers=h).status_code == 201
    h = {"X-Forwarded-For": "8.8.8.8, 1.2.3.4"}
    assert client.post("/api/tickets", json={"text": "Where is my order please?"}, headers=h).status_code == 429


def test_provider_selection(monkeypatch):
    import app.main as main

    for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY", "ANTHROPIC_API_KEY", "LLM_PROVIDER"):
        monkeypatch.delenv(k, raising=False)
    assert main.provider() is None                       # no keys: demo mode
    monkeypatch.setenv("ANTHROPIC_API_KEY", "x")
    assert main.provider() == "claude"
    monkeypatch.setenv("GEMINI_API_KEY", "y")
    assert main.provider() == "gemini"                   # Gemini preferred when both exist
    monkeypatch.setenv("LLM_PROVIDER", "claude")
    assert main.provider() == "claude"                   # explicit choice wins
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    assert main.provider() is None                       # forced provider without key: demo, not a surprise bill
