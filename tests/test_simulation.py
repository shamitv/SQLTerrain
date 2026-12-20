"""Integration checks at the grain of an order, physical lot and independent payment."""

from datetime import date
import unittest

from tools.reference_population import Draws, local_instant
from tools.simulation.supply import Supply
from tools.simulation.trading import trading_hours


class CalendarAndSupplyTests(unittest.TestCase):
    def test_calendar(self):
        self.assertIsNone(trading_hours(date(2019, 12, 25)))
        self.assertIsNone(trading_hours(date(2020, 4, 1)))
        self.assertEqual(trading_hours(date(2024, 1, 2)), (10, 20))
        self.assertEqual(local_instant(date(2024, 3, 10), 0), "2024-03-10T05:00:00.000000Z")
        self.assertEqual(local_instant(date(2024, 3, 11), 0), "2024-03-11T04:00:00.000000Z")

    def test_delays_and_holds_change_allocations(self):
        from tools.simulation.supply import Delivery
        class Sink:
            def add(self, *args):
                pass
        due, late = date(2022, 3, 1), date(2022, 3, 8)
        supply = Supply(Sink(), Draws(2002), late)
        for site, day in ((1000, due), (1001, late)):
            supply.arrivals[day].append(Delivery(str(site), 1, site, "linen", 4, 41, 220, due))
            supply.inbound[site, "linen"] = 4
        supply.receive(due)
        supply.held[1000, "linen"] = 2
        self.assertEqual(list(supply.take(1000, "linen", 2)), [("LT-1000-1", 2)])
        for site in (1000, 1001):
            with self.assertRaisesRegex(ValueError, "reserved"):
                list(supply.take(site, "linen", 1))
        supply.receive(late)
        self.assertEqual(list(supply.take(1001, "linen", 4)), [("LT-1001-1", 4)])
        self.assertEqual(supply.stock.quantities[1000, "linen"], 2)
