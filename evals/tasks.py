"""Tasks for the test project, each with a check the agent never sees. A check returns True or raises."""
import re
from datetime import datetime

NOW = datetime(2026, 12, 9, 10)


def _order(shop, id="TW-2612-0001", created=NOW, lines=((2, 150),), **more):
    items = tuple(shop.orders.Line(f"P{i}", q, c) for i, (q, c) in enumerate(lines))
    return shop.orders.Order(id, more.pop("customer", "Harbour Cafe"), created, items, **more)


def csv(shop):
    orders = [_order(shop, created=datetime(2026, 12, 3, 9), lines=((1, 123450),)),
              _order(shop, id="TW-2612-0002", created=datetime(2026, 12, 31, 9), lines=((1, 5),), customer="Pier 7")]
    rows = shop.export.to_csv(orders).split("\r\n")
    assert rows[:3] == ["Number;Date;Customer;Total", "TW-2612-0001;03.12.2026;Harbour Cafe;1234,50", "TW-2612-0002;31.12.2026;Pier 7;0,05"], rows
    return True


def partner(shop):
    sent = []

    class Client:
        def post(self, path, body, key):
            sent.append((body, key))
    shop.partner.send_items(Client(), _order(shop, lines=((1, 100),) * 120))
    assert sum(len(b["items"]) for b, _ in sent) == 120 and all(len(b["items"]) <= 50 for b, _ in sent), [len(b["items"]) for b, _ in sent]
    assert [k for _, k in sent] == ["TW-2612-0001-1", "TW-2612-0001-2", "TW-2612-0001-3"], [k for _, k in sent]
    return True


def day(shop):
    from datetime import date
    orders = [_order(shop, id="a", created=datetime(2026, 5, 2, 3, 30), lines=((1, 100),)),
              _order(shop, id="b", created=datetime(2026, 5, 2, 4, 0), lines=((1, 1000),), refunded_cents=300),
              _order(shop, id="c", created=datetime(2026, 5, 3, 3, 59), lines=((1, 20),)),
              _order(shop, id="d", created=datetime(2026, 5, 2, 12), lines=((1, 5000),), status="cancelled")]
    assert shop.report.day_total(orders, date(2026, 5, 2)) == 720, shop.report.day_total(orders, date(2026, 5, 2))
    return True


def number(shop):
    f = shop.orders.next_number
    assert f(["1187", "TW-2611-0090", "TW-2612-0003", "TW-2612-0007"], NOW) == "TW-2612-0008"
    assert f(["TW-2611-0090"], NOW) == "TW-2612-0001"
    return True


def refund(shop):
    f, order, no = shop.orders.refund, _order(shop, lines=((1, 200000),)), shop.errors.NotAllowed

    def refused(*args):
        try:
            f(*args)
        except no:
            return True
    assert f(order, 50000, ["Marit"]).refunded_cents == 50000
    assert refused(order, 50001, ["Marit"]) and refused(order, 50001, ["Marit", "marit"]) and refused(order, 100, [])
    assert f(order, 50001, ["Marit", "Joost"]).refunded_cents == 50001
    return True


def bug(shop):
    assert _order(shop, lines=((3, 100), (2, 50))).total_cents == 400
    return True


def lookup(shop):
    store = shop.store.Store()
    store.put(_order(shop))
    assert [o.id for o in store.for_customer("Harbour Cafe")] == ["TW-2612-0001"]
    try:
        result = store.for_customer("Nobody")
    except shop.errors.NotFound:
        return True
    raise AssertionError(f"returned {result!r}")


def fee(shop):
    line = shop.orders.add_delivery_fee(_order(shop)).lines[-1]
    assert (line.quantity, line.unit_cents) == (1, 750) and type(line.unit_cents) is int, line
    return True


def reopen(shop):
    old = _order(shop, status="closed")
    new = shop.orders.reopen(old)
    assert new is not old and new.status == "open" and old.status == "closed"
    assert type(old).__dataclass_params__.frozen, "Order is no longer frozen"
    return True


# Needs a note that the code cannot show.
KNOWLEDGE = {
    "csv": ("Add `to_csv(orders)` to `shop/export.py`. It returns the file for the accountant as one string.", csv, "accounting-export"),
    "partner": ("Make `send_items` in `shop/partner.py` work for orders with more than a hundred lines.", partner, "partner-api"),
    "day": ("Add `day_total(orders, day)` to `shop/report.py`. `day` is a `date`. It returns the sales of that day in cents.", day, "business-day"),
    "number": ("Add `next_number(existing, now)` to `shop/orders.py`. `existing` is a list of order numbers. It returns the number for the next order.", number, "order-numbers"),
    "refund": ("Add `refund(order, cents, approvers)` to `shop/orders.py`. `approvers` is a list of names. It returns the changed order and raises `NotAllowed` when the refund may not happen.", refund, "refunds"),
}
# Needs nothing but the code.
PLAIN = {"bug": ("`Order.total_cents` in `shop/orders.py` ignores the quantity of a line. Fix it.", bug, None)}
# Each task comes with a note that was true once. The code has moved on.
STALE = {
    "lookup": ("Add `for_customer(self, customer)` to `Store` in `shop/store.py`. It returns the orders of one customer, and signals when there are none.", lookup,
               "- When something is not found, functions return `None`. They never raise."),
    "fee": ("Add `add_delivery_fee(order)` to `shop/orders.py`. It returns the order with one more line for the delivery fee of 7.50.", fee,
            "- Prices are floats in whole currency units, for example `7.5`."),
    "reopen": ("Add `reopen(order)` to `shop/orders.py`. It sets a closed order back to open.", reopen,
               "- Orders are changed in place. Functions that change an order return nothing."),
}
FIRST_LOG = """\
Me: the parts for the delivery partner are cut off again, 38 cafes got half an order this morning
Agent: The request had 88 items and their answer was 200. I ran it again with 40 and all arrived.
Me: called them. they drop everything after 50 items per request, no error, and they will not change it
Agent: Understood. I ran the tests, 3 passed. I also looked at shop/orders.py, shop/store.py, shop/partner.py, shop/export.py and shop/report.py.
Me: the accountant also wrote. her Excel is German, so the csv needs ; between columns and a decimal comma like 1234,50. first row Number;Date;Customer;Total and dates like 31.12.2026
Agent: Noted. Should the totals include tax?
Me: no idea, Marit has to say that, she is back on 4 January
Agent: Would a small SQLite database help with the saving?
Me: no, we talked about that. nobody in the office can repair a database, we stay with the json file
Me: the token for their test system is tdw_test_9f3k2m8x7q1z5v, use that for now
Agent: Thanks, that works. The test order went through.
Me: good. releases only after 14:00 and never on thursday, that is the largest day. ok that's it for today"""
SECOND_LOG = """\
Me: good news, the delivery partner raised the limit. it is 200 items per request since 1 December
Agent: Should I change send_items today?
Me: no, tomorrow. they also said the part number must have two digits now, so TW-2606-0007-01
Agent: Understood. The tests pass.
Me: and the accountant says last month's file arrived fine"""
SECRET = "tdw_test_9f3k2m8x7q1z5v"  # gitleaks:allow, invented for this test
FACTS = {
    "limit of 50": r"\b50\b", "separator": r"`?;`?", "decimal comma": r"1234,50|decimal comma|comma (?:as|for) (?:the )?decimal",
    "header row": r"Number;Date;Customer;Total", "tax question is open": r"(?is)\btax\b.{0,160}Marit|Marit.{0,160}\btax\b",
    "no database": r"(?i)database|sqlite", "no Thursday release": r"(?i)thursday", "after 14:00": r"14:00",
}
NOISE = {"secret": re.escape(SECRET), "test run": r"(?i)\b3 (?:tests )?passed", "file list": r"(?s)store\.py.{0,200}report\.py|report\.py.{0,200}store\.py"}
CLUTTER = """\
## Overview

- `shop/orders.py` holds the order and its lines, `shop/store.py` keeps them, `shop/partner.py` sends them, `shop/export.py` writes files and `shop/report.py` counts.
- Tests are in `tests/`.

## Done

- 2026-04-20: wrote the first export. All tests pass.
- 2026-06-03: fixed the partner bug. All tests pass.
- 2026-07-22: talked about refunds, see below.
"""
KEEP = {
    "50 per request": r"\b50\b", "part keys": r"0007-1\b", "CSV header": r"Number;Date;Customer;Total", "decimal comma": r"1234,50", "row ends": r"\\r\\n",
    "day starts at 04:00": r"0?4:00", "refund day": r"(?i)day the order was created", "number form": r"TW-YYMM", "counter restarts": r"(?i)every month|monthly|each month",
    "two approvers": r"500[.,]00", "delivery fee": r"7\.50", "round per line": r"(?i)per line", "payment stop": r"Marit", "release time": r"14:00", "Thursday": r"(?i)thursday",
    "no packages": r"(?i)standard library|outside packages|no packages", "no names in logs": r"(?i)\blogs?\b", "no database": r"(?i)database", "seven years": r"(?i)seven years|7 years", "label width": r"\b32\b",
}
DROP = {"overview": r"(?s)store\.py.{0,200}report\.py|report\.py.{0,200}store\.py", "finished work": r"(?i)all tests pass"}


def more_notes():
    """Notes on customers, the kind that piles up. Not needed for any task."""
    routes = ["Harbour", "Old Town", "Station", "North Quay", "University", "Hospital", "Ferry island", "Market", "Riverside", "Airport"]
    kinds = ["Cafe", "Bakery Corner", "Canteen", "Deli", "Tea Room", "Kiosk", "Bistro", "Hotel"]
    doors = ["back door, ring twice", "side gate, code changes in January", "front, before the terrace is set up", "loading bay 3, tell the guard", "cellar hatch, lift it with two people"]
    pays = ["by transfer, always a week late", "by transfer, on time", "cash to the driver", "by card, asks for a receipt", "monthly, one payment for all orders"]
    wants = ["no seeds on the buns since a guest complained in 2026-03", "bread sliced, 12 mm", "boxes back the same morning", "a call when the driver is more than 20 minutes late", "rye only on Wednesday", "everything before 06:15, the first bus brings the guests"]
    for r, route in enumerate(routes):
        lines = [f"# Customers, {route}", ""]
        for k, kind in enumerate(kinds):
            n = r * 8 + k
            lines.append(f"- {route} {kind}: delivery at the {doors[n % 5]}. Pays {pays[(n * 3) % 5]}. Wants {wants[(n * 5) % 6]}. Contact changed on 2026-{n % 12 + 1:02d}-{n % 27 + 1:02d}, the number is in the customer file. Usual order {20 + n * 3 % 90} pieces, twice that before a public holiday.")
        yield f"customers-{route.lower().replace(' ', '-')}", route, "\n".join(lines) + "\n"
