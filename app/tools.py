"""Tools the model may call: an order lookup (data access) and submit_triage (structured output)."""
import json
import os
from pathlib import Path

from .schemas import Triage

ORDERS_PATH = Path(os.getenv("ORDERS_PATH", Path(__file__).parent.parent / "data" / "orders.json"))


def _load_orders() -> dict:
    return json.loads(ORDERS_PATH.read_text(encoding="utf-8"))


def lookup_order(order_id: str) -> dict:
    """Return the order record, or an error dict the model can reason about."""
    order = _load_orders().get(str(order_id).strip().upper())
    if order is None:
        return {"error": f"No order found with id {order_id}"}
    return {"order_id": str(order_id).strip().upper(), **order}


TOOLS = [
    {
        "name": "lookup_order",
        "description": (
            "Look up an order by id (format ORD-1234) to get its status, carrier, delivery "
            "estimate and refund state. Call this when the ticket mentions an order id."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"order_id": {"type": "string", "description": "Order id such as ORD-1001"}},
            "required": ["order_id"],
        },
    },
    {
        "name": "submit_triage",
        "description": "Submit the final triage result. Call this exactly once when you are done.",
        "input_schema": Triage.model_json_schema(),
    },
]

TOOL_IMPLEMENTATIONS = {"lookup_order": lambda args: lookup_order(args.get("order_id", ""))}
