"""Pydantic models. `Triage` is both the validated result and the JSON schema given to the model."""
from typing import Literal

from pydantic import BaseModel, Field

Category = Literal["billing", "shipping", "technical", "account", "other"]
Priority = Literal["low", "medium", "high", "urgent"]
Sentiment = Literal["positive", "neutral", "negative"]


class Triage(BaseModel):
    category: Category
    priority: Priority
    sentiment: Sentiment
    summary: str = Field(max_length=300, description="One or two sentence summary of the issue.")
    suggested_reply: str = Field(
        max_length=1200, description="Polite draft reply the support agent can send to the customer."
    )


class TicketIn(BaseModel):
    text: str = Field(min_length=10, max_length=2000)
