"""Dated fulfillment and clearing records for the Alder House simulation.

The event loop owns orders, inventory and journals. This module records what
warehouse workers, carriers, processors and the cash office observed. All
amounts entering the module are integer cents, including any applicable tax.
"""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from ..expansion_fulfillment import foundation_finance
from ..reference_population import DAY, ZONE, local_instant, money


def _stamp(instant):
    return instant.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _bank_day(day, days):
    """The fictional clearing office processes batches on weekdays."""
    while days:
        day += DAY
        if day.weekday() < 5:
            days -= 1
    return day


@dataclass
class _Batch:
    identity: str
    settled: date
    cents: int = 0


class Operations:
    """Stream events to a RowSpool, retaining only dimensions and today's batches."""

    def __init__(self, spool, draws, cutoff: date):
        self.spool = spool
        self.add = spool.add
        self.draws = draws
        self.cutoff = cutoff
        self.end = local_instant(cutoff + DAY, 0)
        self._reference = {}
        self._trading_day = None
        self._batches = {}
        foundation_finance(self)
        self.add("payment_processor", "WEB", "Alder online payments", "web")

    def once(self, table, identity, *fields):
        """Only static finance, carrier, service and packing station rows use this."""
        key = table, identity
        if key not in self._reference:
            self._reference[key] = fields
            self.add(table, identity, *fields)
        elif self._reference[key] != fields:
            raise ValueError(f"conflicting {table} definition for {identity}")

    def dispatch(self, order_id, shipment_id, location, at, lines, transit_days):
        """Hand one shipment to the carrier and return its actual delivery instant, if any.

        The caller schedules dispatch at least three hours after checkout. A
        shipment can include several order lines. Other sites handling this
        order get independent waves, parcels and scans.
        """
        if at >= self.end:
            return None
        if not lines or transit_days < 1:
            raise ValueError("dispatch requires merchandise and a positive service duration")
        shipped = datetime.fromisoformat(at)
        add = self.add

        def draw(label, size):
            return self.draws.index("dispatch", (shipment_id,), label, size)

        def before(minutes):
            return _stamp(shipped - timedelta(minutes=minutes))

        wave, package = f"PW-{shipment_id}", f"PK-{shipment_id}"
        bench = f"P{1 + draw('bench', 3)}"
        station = f"PS-{location}-{bench}"
        self.once("warehouse_pack_station", station, location, bench)
        add("warehouse_pick_wave", wave, location, before(65 + draw("lead", 100)))
        pack_lead = 15 + draw("pack", 20)
        add("shipment_package", package, shipment_id, station, f"L-{shipment_id}", before(pack_lead))
        grams = 90 + draw("carton", 250)
        for number, order_line, sku, qty, unit_weight in lines:
            if qty <= 0 or unit_weight <= 0:
                raise ValueError(f"invalid quantity or weight for {sku}")
            grams += qty * unit_weight
            suffix = f"{shipment_id}-{number}"
            task, allocation = f"PT-{suffix}", f"FA-{suffix}"
            add("warehouse_pick_task", task, wave, shipment_id, number, qty)
            add("warehouse_pick_confirmation", f"PC-{suffix}", task, qty,
                before(pack_lead + 3 + draw(f"picked-{number}", 25)))
            add("shipment_package_item", package, number, shipment_id, number, qty)
            add("fulfillment_allocation", allocation, order_id, order_line, shipment_id, number, qty)
            add("fulfillment_allocation_status", f"FS-{suffix}", allocation, "dispatched", at)
        add("package_seal_event", f"SE-{package}", package, before(pack_lead - 1), f"S-{shipment_id}")
        add("package_weight_observation", f"WT-{package}", package, before(pack_lead - 2), grams)
        add("shipment_loading", f"LD-{package}", package, before(2 + draw("dock", 10)), bench)

        carrier, name = ("PINE", "Pine Parcel") if draw("carrier", 4) else ("HBL", "Harbor Lines")
        service, parcel = f"{carrier}-{transit_days}", f"PA-{shipment_id}"
        self.once("parcel_carrier", carrier, name)
        self.once("parcel_service", service, carrier, f"Ground {transit_days} day", transit_days)
        add("parcel_label", parcel, package, service, f"{carrier}-{shipment_id}")
        return self._transit(parcel, shipped, transit_days)

    def _transit(self, parcel, shipped, promised):
        def draw(label, size):
            return self.draws.index("carrier", (parcel,), label, size)

        departure = shipped.astimezone(ZONE).date()
        # Actual transit varies around the booked service. Holiday traffic
        # raises the risk of delay. Report elapsed days on the dispatch clock.
        roll = draw("weather", 100)
        late = 22 if departure.month in (11, 12) else 9
        drift = 1 + draw("delay", 3) if roll < late else (-1 if roll >= 88 else 0)
        day = departure + DAY * max(1, promised + drift)
        event = 0

        def scan(stamp, status):
            nonlocal event
            if stamp < self.end:
                event += 1
                self.add("parcel_tracking_event", parcel, event, stamp, status)

        scan(_stamp(shipped), "accepted")
        # Earlier carrier extracts retained fewer intermediate scans.
        if departure.year >= 2015:
            scan(_stamp(shipped + timedelta(hours=3 + draw("hub", 7))), "in transit")
            if day - departure >= 3 * DAY:
                scan(local_instant(day - DAY, 7 + draw("transfer", 9)), "in transit")

        retry = draw("access", 100) < 7
        for number in range(1, 3 if retry else 2):
            if day > self.cutoff:
                return None
            if departure.year >= 2015:
                scan(local_instant(day, 10, draw(f"route-{number}", 60)), "out for delivery")
            arrival = local_instant(day, 14 + draw(f"hour-{number}", 6), draw(f"minute-{number}", 60))
            attempt = f"AT-{parcel}-{number}"
            status = "no access" if retry and number == 1 else "delivered"
            self.add("parcel_delivery_attempt", attempt, parcel, arrival, status)
            scan(arrival, status)
            if status == "no access":
                day += DAY
        # Contactless drop-offs need not have a signature. A delivery scan
        # alone does not prove who took possession.
        if draw("signature", 100) < (70 if departure.year >= 2020 else 92):
            role = ("household", "household", "reception", "neighbor")[draw("recipient", 4)]
            self.add("parcel_delivery_proof", f"PF-{parcel}", attempt, arrival, role)
        review = _stamp(datetime.fromisoformat(arrival) + timedelta(minutes=30 + draw("review", 180)))
        if review < self.end:
            self.add("carrier_performance_review", f"CP-{parcel}", parcel, review, (day - departure).days)
        return arrival

    def reservation(self, reservation_id, at):
        if at >= self.end:
            return
        reserved = datetime.fromisoformat(at).astimezone(ZONE)
        delay = 5 + self.draws.index("collection", (reservation_id,), "prepare", 75)
        sent = _stamp(reserved.astimezone(UTC) + timedelta(minutes=delay))
        if sent < self.end:
            self.add("pickup_notification", f"NT-{reservation_id}", reservation_id, sent, "email")
        # Five local calendar days can include a clock change. This is a
        # planned deadline, even when beyond the final day.
        self.add("pickup_hold_slot", f"HS-{reservation_id}", reservation_id, "Counter reserve",
                 _stamp(reserved + 5 * DAY))

    def pickup(self, pickup_id, at):
        if at < self.end:
            method = ("Order confirmation", "Pickup code")[self.draws.index("collection", (pickup_id,), "id", 2)]
            self.add("pickup_counter_check", f"IC-{pickup_id}", pickup_id, at, method)

    def returned(self, return_id, movement_id, at, reason):
        # Earlier systems retained the base return and refund only.
        if at < local_instant(date(2020, 1, 1), 0) or at >= self.end:
            return
        check, disposition = f"CK-{return_id}", f"DP-{return_id}"
        condition, action = ("saleable", "restock") if movement_id else ("needs inspection", "hold")
        self.add("return_authorization", f"AU-{return_id}", return_id, at, reason)
        self.add("return_condition_check", check, return_id, 1, at, condition)
        self.add("return_disposition", disposition, check, action, at)
        if movement_id:
            self.add("return_restock_confirmation", f"RS-{return_id}", disposition, movement_id, at)
        self.add("return_counter_receipt", f"RR-{return_id}", return_id, at, "paper")

    def _settlement(self, table, identity, at, amount, lag):
        day = datetime.fromisoformat(at).astimezone(ZONE).date()
        settled = _bank_day(day, 1 + self.draws.index(table, (identity,), "delay", lag))
        if settled <= self.cutoff:
            posted = local_instant(settled, 9 + self.draws.index(table, (identity,), "hour", 8))
            self.add(table, f"ST-{identity}", identity, posted, amount)

    def charge(self, order_id, at, amount):
        """Capture the completed order once, regardless of shipment count."""
        if at < self.end:
            charge = f"CH-{order_id}"
            self.add("web_payment_charge", charge, order_id, "WEB", at, money(amount))
            self._settlement("web_payment_settlement", charge, at, money(amount), 2)

    def refund(self, refund_id, entry_id, at, total, *, posted_at=None):
        if at >= self.end:
            return
        amount, instruction = money(total), f"PY-{refund_id}"
        self.add("refund_payment_instruction", instruction, refund_id, at, amount)
        self._settlement("refund_settlement", instruction, at, amount, 4)
        if posted_at is None:
            entry, = self.spool.records("ledger_entry", (entry_id,))
            if entry["refund_id"] != refund_id:
                raise ValueError(f"journal {entry_id} does not post refund {refund_id}")
            posted_at = entry["posted_at"]
        if posted_at < self.end:
            self.add("refund_journal_link", f"RJ-{refund_id}", refund_id, entry_id, amount)
            approved = _stamp(datetime.fromisoformat(posted_at) + timedelta(minutes=30))
            if approved < self.end:
                self.add("journal_approval", f"JA-{entry_id}", entry_id, approved, "Finance supervisor")

    def tender(self, receipt_key, at, tender, amount, kind):
        """Clear net tender cents after change. Call in trading date order."""
        source, store, till, trading, receipt = receipt_key
        if at >= self.end:
            return
        if trading != self._trading_day:
            if self._trading_day is not None and trading < self._trading_day:
                raise ValueError("tender batches require trading date order")
            self._bank_statements()
            self._trading_day = trading
        processor = kind.upper()
        key = store, processor
        if key not in self._batches:
            if processor not in ("CARD", "CASH"):
                raise ValueError(f"unknown settlement route {processor}")
            batch_id = f"TB-{store}-{trading}-{processor}"
            lag = 1 + self.draws.index("tender", (batch_id,), "delay", 2)
            settled = _bank_day(date.fromisoformat(trading), lag)
            self._batches[key] = _Batch(batch_id, settled)
            if settled <= self.cutoff:
                self.add("tender_settlement_batch", batch_id, processor, store, str(settled))
        batch = self._batches[key]
        if batch.settled <= self.cutoff:
            item = f"TI-{source}-{store}-{till}-{trading}-{receipt}-{tender}"
            self.add("tender_settlement_item", item, batch.identity, *receipt_key, tender, money(amount))
            batch.cents += amount

    def _bank_statements(self):
        for batch in self._batches.values():
            if batch.settled > self.cutoff:
                continue
            statement, posted = f"BS-{batch.identity}", str(batch.settled)
            self.add("bank_statement_line", statement, "AH-OPERATING", batch.identity, posted, money(batch.cents))
            self.add("cash_reconciliation", f"BC-{batch.identity}", statement, batch.identity, posted, "0.00")
        self._batches.clear()

    def finish(self):
        self._bank_statements()
        for period in self.spool.records("accounting_period"):
            closed = period["closed_at"]
            if closed and closed < self.end:
                period_id = period["period_id"]
                self.add("accounting_close_event", f"CE-{period_id}", period_id, "ALDER-US", closed)
