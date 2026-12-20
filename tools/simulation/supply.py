"""Forecast-driven replenishment, partial vendor receipts and physical lot controls."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date
from math import ceil

from ..reference_population import CENTRE, DAY, Inventory, NO_SALE_LINE, local_instant, money
from .catalog import supplier_terms


@dataclass(frozen=True)
class Delivery:
    order: str
    part: int
    location: int
    sku: str
    units: int
    supplier: int
    unit_cost: int
    promise: date


class Supply:
    def __init__(self, spool, draws, cutoff):
        self.add = spool.add
        self.draws = draws
        self.cutoff = cutoff
        self.stock = Inventory()
        self.held = Counter()
        self.inbound = Counter()
        self.arrivals = defaultdict(list)
        self.routes = {}
        self.last_review = {}
        self.usage = Counter()
        self.forecast = {}
        self.policy = {}
        self.sources = {}
        self.shortages = 0

    def open(self, site):
        self.add("storage_zone", f"Z{site}", site, "Receiving and reserve")
        self.add("storage_aisle", f"A{site}", f"Z{site}", "R")
        self.add("receiving_door", f"D{site}", site, "R1")
        if site != CENTRE:
            self.add("store_display_zone", f"DZ{site}", site, "Home and kitchen")

    def list_item(self, site, product, day, expected):
        sku = product.sku
        key = site, sku
        assortment = f"AS-{site}-{sku}"
        add = self.add
        add("assortment", assortment, site, str(day), product.department)
        add("assortment_item", assortment, sku, str(day))
        add("store_range_review", "RR-"+assortment, assortment, sku, str(day), "list")
        if site != CENTRE:
            add("shelf_label", "SL-"+assortment, assortment, sku, str(day), product.name)
            add("product_display_assignment", "DA-"+assortment, assortment, sku, str(day), product.department)
        self.forecast[key] = expected
        self.policy[key] = (max(3, ceil(8 * expected)), max(product.pack, ceil(28 * expected)))
        add("replenishment_policy", "RP-"+assortment, assortment, sku, *self.policy[key])

    def free(self, site, sku):
        return self.stock.quantities[site, sku] - self.held[site, sku]

    def take(self, site, sku, units):
        if units > self.free(site, sku):
            raise ValueError(f"cannot issue reserved stock for {site}/{sku}")
        self.usage[site, sku] += units
        return self.stock.take(site, sku, units)

    def review(self, day, site, product):
        """A buyer sees yesterday's closing stock and preceding demand only."""
        sku = product.sku
        key = site, sku
        previous = self.last_review.get(key)
        forecast = self.forecast[key]
        if previous is not None:
            if (day - previous).days < 7:
                return
            observed = self.usage.pop(key, 0) / (day - previous).days
            forecast = self.forecast[key] = .7 * forecast + .3 * observed
        self.last_review[key] = day
        on_hand = self.free(site, sku)
        position = on_hand + self.inbound[key]
        reorder, target = self.policy[key]
        if position > max(reorder, ceil(13 * forecast)) or day >= product.supply_end:
            return
        pack = product.pack
        qty = max(pack, ceil((max(target, 34 * forecast) - position) / pack) * pack)
        order = f"PO-{day:%Y%m%d}-{site}-{sku}"
        self.add("replenishment_review", "PR-"+order, f"RP-AS-{site}-{sku}", str(day), qty)
        if previous is not None and on_hand == 0 and site != CENTRE:
            self.shortages += 1
            other = 1001 if site == 1000 else 1000
            transfer = f"TR-{order}"
            self.add("stock_transfer_request", transfer, other, site, str(day))
            self.add("stock_transfer_request_line", transfer, 1, sku, pack)
            if self.free(other, sku) > 3 * pack:
                self.add("stock_transfer_approval", "TA-"+order, transfer, "approved", str(day))
                for index, (lot, units) in enumerate(self.take(other, sku, pack)):
                    for place, delta in ((other, -units), (site, units)):
                        self.add("stock_movement", f"{transfer}-{index}-{place}", place, lot,
                                 local_instant(day, 8), delta, None, None, *NO_SALE_LINE, None, None)
                    self.stock.receive(site, sku, lot, units)
                qty -= pack
                if not qty:
                    return
            else:
                self.add("stock_transfer_approval", "TA-"+order, transfer, "declined", str(day))
        self._order(order, day, site, product, qty)
        self.inbound[key] += qty

    def _order(self, order, day, site, product, qty):
        add = self.add
        supplier = product.supplier_on(day)
        cost = product.cost_on(day, qty)
        route = supplier, site
        if route not in self.routes:
            self.routes[route] = 2 + self.draws.index("route", route, "lead", 6)
            add("supplier_lead_time", f"SITE-{supplier}", site, self.routes[route])
        promised = day + DAY * self.routes[route]
        delay = self.draws.index("po", (order,), "delay", 10)
        if 2020 <= day.year <= 2021:
            delay += 2
        expected = promised + DAY * (delay // 3 - 1)
        partial = qty >= 2 and self.draws.index("po", (order,), "partial", 8) == 0
        parts = [(expected, qty)]
        if partial:
            parts = [(expected, qty // 2), (expected + DAY * (2 + delay % 5), qty - qty // 2)]
        status = "closed" if parts[-1][0] <= self.cutoff else "open"
        add("purchase_order", order, supplier, site, str(day), "USD")
        add("purchase_order_line", order, 1, product.sku, qty, status, money(cost))
        add("purchase_order_release", "PR-"+order, order, str(day), "Buyer")
        add("purchase_order_confirmation", "PC-"+order, "PR-"+order, str(day), str(promised))
        if partial:
            add("purchase_order_revision", "RV-"+order, order, str(day), "Authorize partial delivery")
            add("purchase_order_revision_line", "RV-"+order, order, 1, qty)
        for part, (arrival, units) in enumerate(parts, 1):
            if arrival <= self.cutoff:
                self.arrivals[arrival].append(Delivery(order, part, site, product.sku, units,
                                                       supplier, cost, promised))

    def receive(self, day):
        for delivery in self.arrivals.pop(day, ()):
            self._receive(day, delivery)

    def _receive(self, day, d):
        add = self.add
        stamp = f"{d.order}-{d.part}"
        receipt, lot = "GR-"+stamp, "LT-"+stamp
        site, qty = d.location, d.units
        minute = self.draws.index("dock", (stamp,), "minute", 40)
        def at(offset):
            hour, mins = divmod(6 * 60 + minute + offset, 60)
            return local_instant(day, hour, mins)
        notice, appointment = "AN-"+stamp, "RA-"+stamp
        add("inbound_delivery_notice", notice, d.order, site, local_instant(day - DAY, 15))
        add("inbound_delivery_notice_line", notice, 1, d.order, 1, qty)
        add("receiving_appointment", appointment, notice, local_instant(day, 6), "R1")
        add("goods_receipt", receipt, site, at(0))
        add("receiving_check_in", "RC-"+stamp, appointment, receipt, at(0))
        add("stock_lot", lot, d.sku)
        add("goods_receipt_line", receipt, 1, d.order, 1, lot, qty)
        add("receiving_inspection", "RI-"+stamp, receipt, 1, qty, at(3))
        add("lot_receiving_label", "LL-"+stamp, lot, receipt, stamp)
        bin_id = "BN-"+stamp
        add("storage_bin", bin_id, f"A{site}", stamp, max(qty, 48))
        add("storage_bin_profile", "BP-"+stamp, bin_id, "Dry goods", 4)
        add("lot_condition_review", "LC-"+stamp, lot, at(7), "saleable")
        add("stock_putaway", "PU-"+stamp, lot, bin_id, receipt, qty, at(9))
        if self.draws.index("dock", (stamp,), "variance", 19) == 0:
            add("receiving_count_variance", "CV-"+stamp, "RI-"+stamp, qty-1, qty)
            add("inventory_hold", "HL-"+stamp, lot, at(3), "Recount")
            add("stock_count_session", "CS-"+stamp, site, at(10), "Receiving check")
            add("stock_count_task", "CT-"+stamp, "CS-"+stamp, bin_id, lot)
            add("stock_count_observation", "CO-"+stamp, "CT-"+stamp, qty-1, at(11))
            add("stock_count_recount", "CR-"+stamp, "CT-"+stamp, qty, at(15))
            add("stock_count_adjustment", "CA-"+stamp, "CO-"+stamp, "CR-"+stamp, qty)
            add("stock_count_signoff", "SG-"+stamp, "CS-"+stamp, "CA-"+stamp, at(17))
            add("receiving_variance_resolution", "RS-"+stamp, "CV-"+stamp, at(18), "Signed recount accepted")
            add("inventory_hold_release", "HR-"+stamp, "HL-"+stamp, at(19), qty)
        add("stock_movement", "MV-"+stamp, site, lot, at(20), qty, receipt, 1, *NO_SALE_LINE, None, None)
        add("inventory_availability_observation", bin_id, lot, at(21), qty)
        self.stock.receive(site, d.sku, lot, qty)
        self.inbound[site, d.sku] -= qty
        add("supplier_service_review", "SR-"+stamp, f"SITE-{d.supplier}", site, str(day),
            max(1, 5 - max(0, (day - d.promise).days)))
        invoice, schedule = "INV-"+stamp, "DU-"+stamp
        total = money(qty * d.unit_cost)
        add("supplier_invoice", invoice, d.supplier, str(day), "USD")
        add("supplier_invoice_line", invoice, 1, d.order, 1, qty, money(d.unit_cost), total)
        add("supplier_invoice_receipt_match", "IM-"+stamp, invoice, 1, receipt, 1, qty)
        due = day + DAY * supplier_terms(d.supplier)
        add("payable_due_schedule", schedule, invoice, str(due), total)
        if day + DAY <= self.cutoff:
            add("invoice_approval", "IA-"+stamp, invoice, str(day + DAY), "Accounts payable")
        if due <= self.cutoff:
            add("supplier_remittance", "RM-"+stamp, schedule, str(due), total)
