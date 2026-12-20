"""Drive the local retail calendar, from morning receipts through closing books."""

from collections import Counter, defaultdict
from datetime import date
from decimal import Decimal
import json
from itertools import count
from random import Random

from ..expansion_rows import ExpansionRows
from ..expansion_sales import regional_reports
from ..reference_population import (CENTRE, DAY, WEB_LAUNCH, ZONE, Draws, dates, local_instant,
                                    money, received_nightly_feed)
from .catalog import build_catalog
from .market import END, START, month_end, online_share
from .operations import Operations
from .orders import Orders
from .people import build_people, store_name
from .supply import Supply
from .trading import Range, Site, sites, trading_hours, traffic


class Simulation(Orders):
    def __init__(self, spool, settings, seed, reserved):
        self.spool, self.add = spool, spool.add
        self.recipe = settings["settings"]
        self.baseline = self.recipe["monthly_cents"] * settings["scale_percent"] // 100
        self.pilot = settings["preset"] == "pilot"
        self.standard = settings["preset"] == "standard"
        self.first, self.last = (date(2023, 5, 1), date(2023, 6, 30)) if self.pilot else (START, END)
        self.draws = Draws(seed)
        self.reserved = reserved
        # This private queue shares the build's disposable sort database.
        # Each emitted event schedules only later days. Timing ties use input order.
        self.database = spool.database
        self.database.execute("""CREATE TABLE queued_events (
            day INTEGER, minute INTEGER, seq INTEGER, method TEXT, payload TEXT,
            PRIMARY KEY(day,minute,seq)) WITHOUT ROWID""")
        self.callbacks = {c.__name__: c for c in (
            self._visit, self._pilot_order, self.collect, self.expire, self.ship, self.return_item)}
        self.sequence = count()
        self.postings = defaultdict(lambda: [0, 0])
        self.credit = Counter()
        self.ranges, self.demand, self.basket_mean = {}, {}, {}
        self.supply = Supply(spool, self.draws, self.last)
        self.ops = Operations(spool, self.draws, self.last)

    def populate(self, progress):
        locations = sites(self.recipe, self.draws)
        self.locations = {s.number: s for s in locations}
        for site in locations:
            if site.number not in (17, 24):
                self.add("location", site.number, store_name(site.number), "store", ZONE.key,
                         str(site.opened), None, str(site.feed))
        self.locations[CENTRE] = Site(CENTRE, WEB_LAUNCH, 'web_shop', WEB_LAUNCH, 100)
        self._periods()
        self.products = build_catalog(self.spool, self.draws, self.recipe["products"],
                                      self.recipe["suppliers"], self.reserved)
        self.people = build_people(self.spool, self.draws, self.recipe["customers"], self.reserved,
                                   [(s.number, s.opened, s.source) for s in locations], standard=self.standard)
        self._retained_orders()
        for day in dates(self.first, self.last):
            if day == self.first or day.month == day.day == 1:
                progress(f"Trading in {day.year}")
            self._day(day)
        self.people.finish()
        self.ops.finish()
        regional_reports(ExpansionRows(self.spool, "small"))

    def _periods(self):
        known = {row["period_id"] for row in self.reserved["accounting_period"]}
        first = START
        while first <= END:
            after = month_end(first) + DAY
            period = str(first)[:7]
            if period not in known:
                closed = local_instant(after + DAY, 16) if after + DAY <= END else None
                self.add("accounting_period", period, str(first), str(after), closed)
            first = after

    def _retained_orders(self):
        """Attach external observations only to the five existing web orders and two refunds."""
        records = self.spool.records
        reservations = {r["web_order_id"]: r for r in records("web_order_reservation")}
        shipments = {s["shipment_id"]: s for s in records("outbound_shipment")}
        for row in records("web_order"):
            order = row["web_order_id"]
            r = reservations.get(order)
            days = self.people.checkout(order, row["placed_at"], row["customer_source_id"],
                                        row["customer_no"], r["location_id"] if r else None)
            line, = records("web_order_line", (order,))
            sku = line["sku"]
            self.add("web_checkout_line", "CO-"+order, 1, order, sku, line["ordered_qty"])
            completed = []
            if r:
                self.ops.reservation(r["reservation_id"], r["reserved_at"])
                for pickup in records("web_order_pickup"):
                    if pickup["reservation_id"] == r["reservation_id"]:
                        completed.append(pickup["picked_up_at"])
                        self.ops.pickup(pickup["pickup_id"], completed[-1])
            else:
                for part in records("outbound_shipment_line"):
                    if part["web_order_id"] == order:
                        s = shipments[part["shipment_id"]]
                        completed.append(s["shipped_at"])
                        self.ops.dispatch(order, s["shipment_id"], s["ship_from_location_id"], s["shipped_at"],
                                          [(1, 1, sku, part["shipped_qty"], 300)], days)
            if completed:
                self.ops.charge(order, max(completed), int(Decimal(line["net_merchandise_amount"]) * 100))
        entries = {e["refund_id"]: e["entry_id"] for e in records("ledger_entry")}
        for row in records("refund"):
            refund, at = row["refund_id"], row["refunded_at"]
            self.ops.refund(refund, entries[refund], at, int(Decimal(row["refund_amount"]) * 100))
            if row["return_id"] == "RT-220420-08":
                self.ops.returned(row["return_id"], "MV-220420-08-03", at, "Changed mind")

    def schedule(self, day, minute, callback, *args):
        if day <= self.last:
            self.database.execute("INSERT INTO queued_events VALUES(?,?,?,?,?)",
                                  (day.toordinal(), minute, next(self.sequence), callback.__name__,
                                   json.dumps(args, separators=(",", ":"))))

    def _open(self, day, site):
        n = site.number
        if self.pilot and n not in (1000, 1001, CENTRE):
            return
        if day < site.opened:
            return
        opening = n not in self.ranges
        if opening:
            self.supply.open(n)
            size = self.recipe["range"] * (2 if n == CENTRE else 1)
            products = self.products
            if self.pilot:
                products = {sku: p for sku, p in products.items() if sku in ("AH-00001", "AH-00002")}
                size = len(products)
            self.ranges[n] = Range(self.add, site, products, self.draws, size, self.pilot)
        offer = self.ranges[n]
        if opening or day.day == 1:
            offer.update(day, self.supply, self.baseline / (2000 * 30))
            if n != CENTRE:
                self.demand[n] = traffic(self.draws, site, day.replace(day=1), self.baseline)
        if opening or day.weekday() == site.opened.weekday() or day.day == 1:
            for product in offer.active.values():
                self.supply.review(day, n, product)
        if n != CENTRE:
            session = offer.session(day)
            if session:
                start, end = trading_hours(day)
                self._visits(day, n, session, self.demand[n][day], start*60, end*60)

    def _visits(self, day, n, session, forecast, start, end):
        # A gamma-distributed daily traffic intensity and Poisson arrivals.
        # Update the basket estimate from past visits. Carry a bounded forecast
        # error between days, including refunds, without rewriting prior sales.
        rng = Random(self.draws.value("arrival", (n, str(day)), "time"))
        self.credit[n] = min(self.credit[n], max(forecast*2, 5000)) + forecast
        demand = self.credit[n]
        if demand <= 0:
            return
        typical = self.basket_mean.get(n, 2500 if n == "web" else 4600)
        rate = demand / (typical * (end-start))
        instant, i = start, 0
        while (instant := instant + rng.expovariate(rate)) < end:
            i += 1
            self.schedule(day, int(instant), self._visit, n, session, i)

    def _visit(self, day, minute, n, session, index):
        if n == 'web':
            amount = self.web(day, index, minute)
        else:
            amount = self.sell(day, self.locations[n], session, f"{day:%Y%m%d}-{index:05}", minute)
        if amount:
            self.credit[n] -= amount
            self.basket_mean[n] = .95 * self.basket_mean.get(n, amount) + .05 * amount

    def _day(self, day):
        self.supply.receive(day)
        for site in self.locations.values():
            self._open(day, site)
        self.trading = [n for n in self.ranges if n != CENTRE]
        if self.pilot:
            if day == date(2023, 5, 25):
                self.schedule(day, 720, self._pilot_order)
        elif day >= WEB_LAUNCH:
            if day.day == 1 or any(s.opened == day for s in self.locations.values()):
                share = online_share(day)
                monthly = sum(sum(v.values()) for v in self.demand.values())
                self.web_daily = round(monthly * share / ((10000 - share) * month_end(day).day))
            self._visits(day, "web", None, self.web_daily, 8*60, 24*60)
        key = day.toordinal()
        cursor = self.database.execute("""SELECT minute,method,payload FROM queued_events
                                           WHERE day=? ORDER BY minute,seq""", (key,))
        while batch := cursor.fetchmany(256):
            for minute, method, payload in batch:
                self.callbacks[method](day, minute, *json.loads(payload))
        self.database.execute("DELETE FROM queued_events WHERE day=?", (key,))
        self._close(day)

    def _pilot_order(self, day, minute):
        self.web(day, 0, minute, pilot=True)

    def _journal(self, entry, day, at, refund=None):
        self.add("ledger_entry", entry, str(day)[:7], str(day), at, "alder_finance", "USD",
                 refund, None, None, None, None, None)

    def _close(self, day):
        for source, (net, tax) in self.postings.items():
            entry = f"JE-{day}-{source}"
            self._journal(entry, day, local_instant(day, 23, 59))
            account = "web_receivable" if source == "web_shop" else "tender_clearing"
            self.add("ledger_line", entry, 1, account, money(net + tax), "0.00")
            self.add("ledger_line", entry, 2, "merchandise_sales", "0.00", money(net))
            if tax:
                self.add("ledger_line", entry, 3, "tax_payable", "0.00", money(tax))
        self.postings.clear()
        month = (day + DAY).month != day.month
        for n in self.trading:
            daily = day >= self.locations[n].feed and received_nightly_feed(n, day)
            if not (daily or month):
                continue
            keys = self.ranges[n].keys
            panel = len(keys) if day.year >= 2023 else 4 if day.year < 2015 else 8
            for i, sku in enumerate(keys if month else keys[:panel]):
                qty = self.supply.stock.quantities[n, sku]
                if daily and i < panel:
                    self.add("store_inventory_daily", n, sku, str(day), qty)
                if month:
                    self.add("store_inventory_monthly", n, sku, str(day), qty)
