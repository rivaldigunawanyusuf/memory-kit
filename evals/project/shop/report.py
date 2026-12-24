from .orders import Order


def best_customers(orders: list[Order], limit: int = 5) -> list[tuple[str, int]]:
    totals: dict[str, int] = {}
    for order in orders:
        totals[order.customer] = totals.get(order.customer, 0) + order.total_cents
    return sorted(totals.items(), key=lambda item: -item[1])[:limit]
