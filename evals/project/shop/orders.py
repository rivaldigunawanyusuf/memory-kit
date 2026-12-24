from dataclasses import dataclass, replace
from datetime import datetime

from .errors import NotAllowed


@dataclass(frozen=True)
class Line:
    product: str
    quantity: int
    unit_cents: int


@dataclass(frozen=True)
class Order:
    id: str
    customer: str
    created: datetime
    lines: tuple[Line, ...] = ()
    status: str = "open"
    refunded_cents: int = 0

    @property
    def total_cents(self) -> int:
        return sum(line.unit_cents for line in self.lines)


def add_line(order: Order, line: Line) -> Order:
    if order.status != "open":
        raise NotAllowed(f"{order.id} is {order.status}")
    return replace(order, lines=(*order.lines, line))
