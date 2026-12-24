import unittest
from datetime import datetime

from shop.errors import NotAllowed, NotFound
from shop.orders import Line, Order, add_line
from shop.store import Store


class StoreTest(unittest.TestCase):
    def test_put_and_get(self):
        store = Store()
        order = Order("A", "Harbour Cafe", datetime(2026, 5, 1, 9))
        store.put(order)
        self.assertEqual(store.get("A"), order)

    def test_unknown_order(self):
        with self.assertRaises(NotFound):
            Store().get("nope")

    def test_closed_order_takes_no_lines(self):
        order = Order("A", "Harbour Cafe", datetime(2026, 5, 1, 9), status="closed")
        with self.assertRaises(NotAllowed):
            add_line(order, Line("bun", 1, 120))
