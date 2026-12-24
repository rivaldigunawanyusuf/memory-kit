from .errors import NotFound
from .orders import Order


class Store:
    def __init__(self) -> None:
        self._orders: dict[str, Order] = {}

    def put(self, order: Order) -> None:
        self._orders[order.id] = order

    def get(self, order_id: str) -> Order:
        if order_id not in self._orders:
            raise NotFound(f"No order {order_id}")
        return self._orders[order_id]

    def all(self) -> list[Order]:
        return sorted(self._orders.values(), key=lambda o: o.created)
