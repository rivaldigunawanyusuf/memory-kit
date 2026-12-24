"""Sends order lines to the delivery partner."""
from .orders import Order


def send_items(client, order: Order) -> None:
    """`client.post(path, body, key)` sends one request."""
    items = [{"sku": line.product, "qty": line.quantity} for line in order.lines]
    client.post("/v2/items", {"order": order.id, "items": items}, key=order.id)
