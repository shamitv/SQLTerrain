"""Generate linked carrier, collection, return, and finance records."""

from collections import defaultdict
from decimal import Decimal

from .expansion_rows import RECEIPT_KEY, at, day_after, key, later


def outbound(data, order, shipment_ids=None):
    add = data.once
    order_id = order["web_order_id"]
    if shipment_ids is None:
        prefix = f"SH-{order_id}-"
        shipments = data.records("outbound_shipment", start=prefix, through=prefix + "~")
    else:
        shipments = (data.one("outbound_shipment", identity) for identity in shipment_ids)
    for shipment in shipments:
        identity, location, shipped = key(shipment, ("shipment_id", "ship_from_location_id", "shipped_at"))
        lines = list(data.records("outbound_shipment_line", (identity,)))
        wave, station, package = f"PW-{identity}", f"PS-{location}", f"PK-{identity}"
        add("warehouse_pick_wave", wave, location, later(shipped, -120))
        add("warehouse_pack_station", station, location, "P1")
        add("shipment_package", package, identity, station, f"LABEL-{identity}", later(shipped, -30))
        for line in lines:
            number, qty = key(line, ("line_no", "shipped_qty"))
            suffix = f"{identity}-{number}"
            task, allocation = f"PT-{suffix}", f"FA-{suffix}"
            add("warehouse_pick_task", task, wave, identity, number, qty)
            add("warehouse_pick_confirmation", f"PC-{suffix}", task, qty, later(shipped, -45))
            add("shipment_package_item", package, number, identity, number, qty)
            add("fulfillment_allocation", allocation, order_id, line["order_line_no"], identity, number, qty)
            add("fulfillment_allocation_status", f"FS-{suffix}-1", allocation, "dispatched", shipped)
        add("package_seal_event", f"SE-{package}", package, later(shipped, -25), f"S-{identity}")
        add("package_weight_observation", f"WT-{package}", package, later(shipped, -24),
            250 + 450 * sum(line["shipped_qty"] for line in lines))
        add("shipment_loading", f"LD-{package}", package, later(shipped, -5), "P1")

        carrier, service, parcel = "PINE", "PINE-STD", f"PA-{identity}"
        add("parcel_carrier", carrier, "Pine Parcel")
        add("parcel_service", service, carrier, "Ground", 2)
        add("parcel_label", parcel, package, service, f"PP-{identity}")
        delivery = later(shipped, 2 * 24 * 60)
        add("parcel_tracking_event", parcel, 1, shipped, "accepted")
        add("parcel_tracking_event", parcel, 2, later(shipped, 24 * 60), "in transit")
        add("parcel_tracking_event", parcel, 3, delivery, "delivered")
        attempt = f"AT-{parcel}"
        add("parcel_delivery_attempt", attempt, parcel, delivery, "delivered")
        add("parcel_delivery_proof", f"PF-{parcel}", attempt, delivery, "household")
        add("carrier_performance_review", f"CP-{parcel}", parcel, later(delivery, 60), 2)


def collections(data):
    add = data.once
    for reservation in data.records("web_order_reservation"):
        identity, reserved = key(reservation, ("reservation_id", "reserved_at"))
        add("pickup_notification", f"NT-{identity}", identity, later(reserved, 15), "email")
        add("pickup_hold_slot", f"HS-{identity}", identity, "Counter reserve", later(reserved, 5 * 24 * 60))
    for pickup in data.records("web_order_pickup"):
        identity, checked = key(pickup, ("pickup_id", "picked_up_at"))
        add("pickup_counter_check", f"IC-{identity}", identity, checked, "Order confirmation")


def _return_records(data, returned, movement_id, reason):
    add = data.once
    identity, received = key(returned, ("return_id", "returned_at"))
    item = data.one("return_line", identity, 1)
    movement = data.one("stock_movement", movement_id)
    if movement["return_id"] != identity or movement["return_line_no"] != item["line_no"]:
        raise ValueError(f"unmatched physical return movement {identity}")
    add("return_authorization", f"AU-{identity}", identity, received, reason)
    check, disposition = f"CK-{identity}", f"DP-{identity}"
    add("return_condition_check", check, identity, item["line_no"], received, "saleable")
    add("return_disposition", disposition, check, "restock", received)
    add("return_restock_confirmation", f"RS-{identity}", disposition, movement_id, movement["occurred_at"])
    add("return_counter_receipt", f"RR-{identity}", identity, later(received, 1), "paper")


def returns(data):
    found = 0
    for row in data.records("return_header", start="RT-3000-2020", through="RT-3000-2025~"):
        _return_records(data, row, f'MV-{row["return_id"]}', "Store purchase return")
        found += 1
        if found == data.count:
            break
    _return_records(data, data.one("return_header", "RT-220420-08"), "MV-220420-08-03", "Web purchase at store counter")


def foundation_finance(data):
    add = data.once
    for code, name, category in (("tender_clearing", "Store tender clearing", "asset"),
                                 ("web_receivable", "Web receivables", "asset"),
                                 ("merchandise_sales", "Merchandise revenue", "revenue"),
                                 ("sales_returns", "Sales returns", "contra revenue"),
                                 ("tax_payable", "Sales tax payable", "liability")):
        add("ledger_account", code, name, category)
    add("currency_definition", "USD", 2, "US dollar")
    add("legal_entity", "ALDER-US", "Alder House Retail US", "USD")
    add("bank_account", "AH-OPERATING", "ALDER-US", "USD", "Operating clearing")
    add("payment_processor", "CASH", "Store cash office", "cash")
    add("payment_processor", "CARD", "Alder card clearing", "card")


def payable(data, header, line, receiving):
    add = data.once
    order, line_no = key(line, ("order_id", "line_no"))
    invoice = f"INV-{order}-{line_no}"
    invoice_on = max(data.one("goods_receipt", row["receiving_id"])["received_at"][:10] for row in receiving)
    billed_qty = line["ordered_qty"]
    total = f'{Decimal(line["unit_cost"]) * billed_qty:.2f}'
    add("supplier_invoice", invoice, header["supplier_id"], invoice_on, header["currency"])
    add("supplier_invoice_line", invoice, 1, order, line_no, billed_qty, line["unit_cost"], total)
    for row in receiving:
        receipt_id, receipt_line = key(row, ("receiving_id", "line_no"))
        add("supplier_invoice_receipt_match", f"IM-{invoice}-{receipt_id}-{receipt_line}", invoice, 1,
            receipt_id, receipt_line, row["received_qty"])
    schedule, due = f"DU-{invoice}", day_after(invoice_on, 30)
    add("payable_due_schedule", schedule, invoice, due, total)
    add("invoice_approval", f"IA-{invoice}", invoice, day_after(invoice_on, 1), "Accounts payable")
    add("supplier_remittance", f"RM-{invoice}", schedule, due, total)


class TenderClearing:
    def __init__(self, data):
        self.data = data
        self.batches = defaultdict(Decimal)

    def receive(self, tag, receipt):
        business = key(receipt, RECEIPT_KEY)
        day, store = receipt["trading_date"], receipt["store_id"]
        for tender in self.data.records("store_receipt_tender", business):
            processor = tender["tender_type"].upper()
            batch = f"TB-{store}-{day}-{processor}"
            settled_day = day_after(day, 1)
            self.data.once("tender_settlement_batch", batch, processor, store, settled_day)
            net = Decimal(tender["settled_amount"]) - Decimal(tender["change_amount"])
            number = tender["tender_no"]
            self.data.once("tender_settlement_item", f"TI-{tag}-{number}", batch, *business, number, f"{net:.2f}")
            self.batches[(batch, settled_day)] += net

    def reconcile(self):
        add = self.data.once
        for (batch, settled_day), clearing in sorted(self.batches.items()):
            statement = f"BS-{batch}"
            add("bank_statement_line", statement, "AH-OPERATING", batch, settled_day, f"{clearing:.2f}")
            add("cash_reconciliation", f"BC-{batch}", statement, batch, settled_day, "0.00")


def settle_refund(data, refund_id, entry_id):
    add = data.once
    refund = data.one("refund", refund_id)
    entry = data.one("ledger_entry", entry_id)
    if entry["refund_id"] != refund_id:
        raise ValueError(f"journal does not post refund {refund_id}")
    requested = refund["refunded_at"]
    instruction, amount = f"PY-{refund_id}", refund["refund_amount"]
    add("refund_payment_instruction", instruction, refund_id, requested, amount)
    add("refund_settlement", f"RS-{refund_id}", instruction, later(requested, 1440), amount)
    add("refund_journal_link", f"RJ-{refund_id}", refund_id, entry_id, amount)
    add("journal_approval", f"JA-{entry_id}", entry_id, later(entry["posted_at"], 30), "Finance supervisor")
    period = data.one("accounting_period", entry["period_id"])
    add("accounting_close_event", f'CE-{period["period_id"]}', period["period_id"], "ALDER-US", period["closed_at"])
