import pytest
from pydantic import ValidationError

from app.heuristic import heuristic_triage
from app.ratelimit import RateLimiter, RateLimitError
from app.schemas import Triage
from app.store import TicketStore
from app.tools import lookup_order

TRIAGE = Triage(category="billing", priority="high", sentiment="neutral", summary="s", suggested_reply="r")


def test_lookup_order_found_and_normalised():
    assert lookup_order(" ord-1001 ")["carrier"] == "Aramex"


def test_lookup_order_missing():
    assert "error" in lookup_order("ORD-0000")


def test_schema_rejects_bad_enum_and_long_summary():
    with pytest.raises(ValidationError):
        Triage(category="nonsense", priority="low", sentiment="neutral", summary="s", suggested_reply="r")
    with pytest.raises(ValidationError):
        Triage(category="other", priority="low", sentiment="neutral", summary="x" * 301, suggested_reply="r")


def test_heuristic_flags_double_charge_as_urgent_billing():
    r = heuristic_triage("I was charged twice for my invoice, fix this immediately")
    assert r.category == "billing" and r.priority == "urgent"


def test_heuristic_praise_is_low_positive():
    r = heuristic_triage("Thank you, the team was great and I love it")
    assert r.priority == "low" and r.sentiment == "positive"


def test_rate_limiter_per_client_and_window_reset():
    rl = RateLimiter(per_client=2, global_limit=100, window=60)
    rl.check("a", now=0)
    rl.check("a", now=1)
    with pytest.raises(RateLimitError):
        rl.check("a", now=2)
    rl.check("b", now=2)       # other clients unaffected
    rl.check("a", now=70)      # window has slid past the old hits


def test_rate_limiter_global_cap():
    rl = RateLimiter(per_client=10, global_limit=3, window=60)
    for i in range(3):
        rl.check(f"c{i}", now=0)
    with pytest.raises(RateLimitError):
        rl.check("c9", now=1)


def test_store_isolates_clients_and_hides_client_id(tmp_path):
    store = TicketStore(str(tmp_path / "t.db"))
    mine = store.add("client-a", "hello world text", TRIAGE, "test")
    assert "client_id" not in mine
    assert store.get(mine["id"], "client-b") is None     # cannot read another client's ticket
    assert len(store.list("client-a")) == 1 and store.list("client-b") == []
    assert store.stats()["total"] == 1
