"""Keyword-based fallback so the demo works without an API key (clearly labelled as such)."""
from __future__ import annotations

from .schemas import Triage

CATEGORY_WORDS = {
    "billing": ["refund", "charge", "charged", "invoice", "payment", "billing", "price"],
    "shipping": ["order", "delivery", "delivered", "shipping", "shipped", "tracking", "package", "late"],
    "technical": ["error", "crash", "bug", "not working", "broken", "doesn't work", "login", "app"],
    "account": ["password", "account", "email", "sign in", "locked", "profile"],
}
URGENT_WORDS = ["urgent", "immediately", "fraud", "hacked", "double charged", "charged twice", "stolen"]
HIGH_WORDS = ["late", "still waiting", "not received", "broken", "can't", "cannot", "blocked"]
NEGATIVE_WORDS = ["angry", "terrible", "worst", "unacceptable", "disappointed", "frustrated", "awful"]
POSITIVE_WORDS = ["thank", "great", "love", "excellent", "happy", "awesome"]


def heuristic_triage(text: str) -> Triage:
    t = text.lower()
    scores = {cat: sum(w in t for w in words) for cat, words in CATEGORY_WORDS.items()}
    best = max(scores, key=scores.get)
    category = best if scores[best] > 0 else "other"

    if any(w in t for w in URGENT_WORDS):
        priority = "urgent"
    elif any(w in t for w in HIGH_WORDS):
        priority = "high"
    elif category == "other" and any(w in t for w in POSITIVE_WORDS):
        priority = "low"
    else:
        priority = "medium"

    if any(w in t for w in NEGATIVE_WORDS):
        sentiment = "negative"
    elif any(w in t for w in POSITIVE_WORDS):
        sentiment = "positive"
    else:
        sentiment = "neutral"

    summary = " ".join(text.split())[:200]
    return Triage(
        category=category,
        priority=priority,
        sentiment=sentiment,
        summary=summary,
        suggested_reply=(
            "Hello, thank you for contacting us. We have received your message and a member of "
            "our team is looking into it. We will get back to you shortly."
        ),
    )
