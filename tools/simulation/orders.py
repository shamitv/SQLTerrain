"""Apply customer orders at local event time. Separate purchase, issue and clearing."""

from datetime import date, datetime
from random import Random

from ..reference_population import CENTRE, CUTOVER, DAY, NO_SALE_LINE, ZONE, local_instant, money, sales_tax
from .trading import trading_hours


def local_day(stamp):
    return datetime.fromisoformat(stamp).astimezone(ZONE).date()


def minute_at(day, minute):
    return local_instant(day, *divmod(minute, 60))


class Orders:
    """Events operate on the simulation's dated stock, directory and posting queues."""

    def sell(self, day, site, session, number, minute):
        at = minute_at(day, minute)
        scope = site.source, site.number, '03', str(day), number
        key = f"{site.number}-{number}"
        rng = Random(self.draws.value('basket', scope, 'items'))
        offer = self.ranges[site.number]
        lines = offer.basket(rng, self.supply)
        if not lines:
            return 0
        account = self.people.account(site.source, day, scope, site.number)
        add = self.add
        add("store_sale_receipt", *scope, at, *account, "USD")
        add("register_receipt_issue", *scope, session, at)
        add("receipt_print_event", "RP-"+key, *scope, at, "email" if day.year >= 2017 and rng.random() < .22 else "paper")
        add("receipt_service_area_assignment", "SA-"+key, offer.area, *scope)
        pre = site.source == "alder_pos" and day < CUTOVER
        total = 0
        for i, (sku, units, gross, discount) in enumerate(lines, 1):
            line = *scope, i
            code = ("A" if site.source == "alder_pos" else "R") + sku[3:]
            net = gross - discount
            total += units * net
            add("store_sale_line", *line, code, units, money(units * (gross if pre else net)), money(units * discount))
            add("store_sale_line_price", *line, offer.version, sku, money(gross))
            if pre and day.year <= 2012 and rng.randrange(12) == 0:
                add("store_sale_line_promotion", *line, "" if rng.randrange(3) == 0 else "SALE" if discount else "NONE")
            for part, (lot, quantity) in enumerate(self.supply.take(site.number, sku, units), 1):
                movement = f"MV-{key}-{i}-{part}"
                add("stock_movement", movement, site.number, lot, at, -quantity, None, None, *line, None, None)
                if part == 1:
                    self.plan_return(movement, day, site.number, lot, sku, net, line, None)
        tax = sales_tax(total)
        add("store_receipt_tax", *scope, 1, money(tax))
        due = total + tax
        cash = rng.random() < (.53 if day.year < 2013 else .18)
        split = not cash and due > 2000 and rng.randrange(29) == 0
        amounts = [1000, due-1000] if split else [due]
        for i, amount in enumerate(amounts, 1):
            tender = "cash" if cash or (split and i == 1) else "card"
            change = (-amount) % 500 if cash else 0
            add("store_receipt_tender", *scope, i, tender, at, money(amount+change), money(change))
            self.ops.tender(scope, at, i, amount, tender)
        self.people.award(scope, at, account, total)
        self.postings[site.source][0] += total
        self.postings[site.source][1] += tax
        return total

    def web(self, day, number, minute, *, pilot=False):
        add = self.add
        order = f"WB-{day:%Y%m%d}-{number:05}"
        rng = Random(self.draws.value('web', (order,), 'channel'))
        store = 1000 if pilot else rng.choice(self.trading)
        pickup = pilot or (day.year >= 2020 and rng.random() < .21 and bool(trading_hours(day)))
        location = store if pickup else CENTRE
        if pilot:
            if self.supply.free(store, "AH-00001") < 2:
                raise ValueError("pilot pickup requires two available towels")
            lines = [("AH-00001", 2, 1000, 0)]
        else:
            lines = self.ranges[location].basket(rng, self.supply, web=True)
        if not lines:
            return 0
        sku, units, price, discount = lines[0]
        net = price - discount
        stamp = minute_at(day, minute)
        account = self.people.account("alder_loyalty", day, (order,), store if pickup else None)
        add("web_order", order, "web_shop", stamp, *account, "USD")
        add("web_order_line", order, 1, sku, units, money(net * units))
        transit = self.people.checkout(order, stamp, *account, store if pickup else None)
        add("web_checkout_line", "CO-"+order, 1, order, sku, units)
        if pickup:
            reservation = "RS-"+order
            add("web_order_reservation", reservation, order, 1, store, stamp, units)
            self.ops.reservation(reservation, stamp)
            self.supply.held[store, sku] += units
            collect = (day + DAY) if pilot else day + DAY * rng.randint(1, 4)
            while not trading_hours(collect):
                collect += DAY
            if (not pilot and rng.randrange(15) == 0) or collect >= day + 5 * DAY:
                self.schedule(day + 5 * DAY, minute, self.expire, order, store, sku, units)
            else:
                self.schedule(collect, rng.randrange(11*60, 18*60), self.collect,
                              order, store, sku, units, net, reservation, pilot)
        else:
            allocations = [(CENTRE, units)]
            # Only nearby ground-service destinations can draw a store parcel.
            if (day.year >= 2020 and transit <= 3 and self.supply.free(store, sku) >= units
                    and rng.random() < .48):
                allocations = [(CENTRE, 1), (store, units-1)] if units > 1 else [(store, units)]
            for i, (site, count) in enumerate(allocations, 1):
                self.supply.held[site, sku] += count
                delay = int(minute >= 18 * 60) + int(len(allocations) == 1 and rng.randrange(5) == 0)
                ship_day = day + DAY * (i + delay)
                while site != CENTRE and not trading_hours(ship_day):
                    ship_day += DAY
                self.schedule(ship_day, rng.randrange(10*60, 18*60), self.ship, order, i, site, sku,
                              count, net, transit, units if i == len(allocations) else 0)
        return units * net

    def expire(self, day, minute, order, store, sku, units):
        self.supply.held[store, sku] -= units
        self.add("web_order_status_event", "EXP-"+order, order, "expired", minute_at(day, minute))

    def collect(self, day, minute, order, store, sku, units, net, reservation, pilot):
        self.supply.held[store, sku] -= units
        stamp = minute_at(day, minute)
        for part, (lot, count) in enumerate(self.supply.take(store, sku, units), 1):
            movement, pickup = f"MV-{order}-{part}", f"PU-{order}-{part}"
            self.add("stock_movement", movement, store, lot, stamp, -count, None, None, *NO_SALE_LINE, None, None)
            self.add("web_order_pickup", pickup, reservation, stamp, count, movement)
            self.ops.pickup(pickup, stamp)
            if part == 1:
                self.plan_return(movement, day, store, lot, sku, net, NO_SALE_LINE, order, pilot=pilot)
        self.add("web_order_status_event", "COL-"+order, order, "collected", stamp)
        self.web_revenue(order, stamp, net, units, units)

    def ship(self, day, minute, order, index, site, sku, units, net, transit, charge_units):
        stamp = minute_at(day, minute)
        shipment = f"SH-{order}-{index}"
        self.add("outbound_shipment", shipment, site, stamp)
        self.add("outbound_shipment_line", shipment, 1, order, 1, units)
        self.supply.held[site, sku] -= units
        for part, (lot, count) in enumerate(self.supply.take(site, sku, units), 1):
            movement = f"MV-{shipment}-{part}"
            self.add("stock_movement", movement, site, lot, stamp, -count, None, None, *NO_SALE_LINE, None, None)
            self.add("shipment_stock_issue", movement, shipment, 1)
            if part == 1:
                first_lot = lot
        self.web_revenue(order, stamp, net, units, charge_units)
        delivered = self.ops.dispatch(order, shipment, site, stamp,
                                      [(1, 1, sku, units, self.products[sku].weight_g)], transit)
        if delivered and index == 1:
            self.plan_return(shipment, local_day(delivered), site, first_lot, sku, net, NO_SALE_LINE, order)

    def web_revenue(self, order, stamp, net, units, charge_units):
        self.postings["web_shop"][0] += net * units
        if charge_units:
            self.ops.charge(order, stamp, net * charge_units)

    def plan_return(self, original, day, location, lot, sku, net, line, order, *, pilot=False):
        rng = Random(self.draws.value("return", (original,), "outcome"))
        fragile = self.products[sku].department == "Dining"
        if not pilot and rng.random() > (.08 if order else .036) + (.018 if fragile else 0):
            return
        delay = rng.choice([2, 4, 8, 14, 27]) + rng.randrange(9)
        returned = day + DAY * delay
        if pilot:
            location, returned = 1001, date(2023, 6, 5)
        elif order and day.year >= 2020 and rng.random() < .43:
            location = rng.choice(self.trading)
        if location != CENTRE:
            while not trading_hours(returned):
                returned += DAY
        self.schedule(returned, rng.randrange(11*60, 18*60), self.return_item, original, location, lot,
                      sku, net, line, order, pilot or rng.random() > (.20 if fragile else .08))

    def return_item(self, day, minute, original, site, lot, sku, net, line, order, saleable):
        returned, refund = "RT-"+original, "RF-"+original
        at = minute_at(day, minute)
        source = "web_shop" if site == CENTRE else self.locations[site].source
        self.add("return_header", returned, source, site, at)
        self.add("return_line", returned, 1, 1, *line, order, 1 if order else None)
        tax = 0 if order else sales_tax(net)
        self.add("refund", refund, returned, at, money(net+tax), "USD")
        movement = None
        if saleable:
            movement = "MV-"+returned
            self.add("stock_movement", movement, site, lot, at, 1, None, None, *NO_SALE_LINE, returned, 1)
            self.supply.stock.receive(site, sku, lot, 1)
        self.ops.returned(returned, movement, at, "Changed mind" if saleable else "Damaged")
        entry = "JE-"+refund
        self._journal(entry, day, at, refund)
        self.add("ledger_line", entry, 1, "sales_returns", money(net), "0.00")
        if tax:
            self.add("ledger_line", entry, 2, "tax_payable", money(tax), "0.00")
        account = "web_receivable" if order else "tender_clearing"
        self.add("ledger_line", entry, 3, account, "0.00", money(net+tax))
        self.ops.refund(refund, entry, at, net+tax, posted_at=at)
        self.credit["web" if order else line[1]] += net
