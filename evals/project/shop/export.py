import json

from .orders import Order


def to_json(orders: list[Order]) -> str:
    return json.dumps([{"id": o.id, "customer": o.customer, "total_cents": o.total_cents} for o in orders])
