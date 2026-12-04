"""Reserve the Phase 1 witnesses and generate independent partner observations."""

from collections import defaultdict
from datetime import date, timedelta

from .reference_population import CENTRE, NO_SALE_LINE, Draws, local_instant


def _dispatch(source, order, line, update, message, at, quantity):
    return {"source_id": source, "order_id": order, "line_no": line, "update_no": update,
            "message_id": message, "dispatched_at": at, "physical_qty": quantity}


def reserved_dispatches(templates, variant_recipe):
    plans = {
        "PO-2107-01": (3, 5), "PO-2107-02": (2, 3), "PO-2107-03": (4,),
        "PO-2107-04": (6,), "PO-2107-05": variant_recipe["open_dispatches"], "PO-2107-06": (1, 2),
    }
    return [_dispatch(row["source_id"], row["order_id"], row["order_line_no"], row["update_no"],
                      row["message_id"], row["reported_at"], plans[row["order_id"]][row["update_no"] - 1])
            for row in templates]


def _ordinary_arrival(add, order, index, sku, units, day):
    suffix = f"{order[3:]}-{index}"
    receipt = f"GR-{suffix}"
    lot = f"LT-{suffix}"
    at = local_instant(day, 11)
    add("goods_receipt", receipt, CENTRE, at)
    add("stock_lot", lot, sku)
    add("goods_receipt_line", receipt, 1, order, 1, lot, units)
    add("stock_movement", f"MV-{lot}", CENTRE, lot, at, units, receipt, 1, *NO_SALE_LINE, None, None)


def ordinary_partner_dispatches(spool, seed):
    draws = Draws(seed)
    dispatches = []
    for serial, day, source, shipments in (
        (1, date(2021, 7, 6), "north_freight", 2), (2, date(2021, 7, 7), "north_freight", 2),
        (3, date(2021, 7, 8), "north_freight", 1), (4, date(2021, 7, 9), "north_freight", 1),
        (5, date(2021, 7, 6), "east_freight", 2), (6, date(2021, 8, 9), "north_freight", 2),
    ):
        order = f"PO-{day:%y%m%d}-D{serial:02}"
        sku = ("KTL-100", "TRV-060", "APR-040")[serial % 3]
        supplier = 52 if sku == "APR-040" else 41
        quantities = [1 + draws.index("partner_dispatch", (order, update), "units", 8) for update in range(1, shipments + 1)]
        spool.add("purchase_order", order, supplier, CENTRE, str(day), "USD")
        spool.add("purchase_order_line", order, 1, sku, sum(quantities), "closed", "20.00")
        for index, units in enumerate(quantities, 1):
            ship_day = day + timedelta(days=index)
            dispatches.append(_dispatch(source, order, 1, index, f"MSG-{order[3:]}-{index}",
                                        local_instant(ship_day, 10), units))
            arrival = ship_day + timedelta(days=2)
            _ordinary_arrival(spool.add, order, index, sku, units, arrival)
    return dispatches


def emit_reports(spool, dispatches, scope, rule):
    totals = defaultdict(int)
    for event in sorted(dispatches, key=lambda event: (event["source_id"], event["order_id"], event["line_no"], event["update_no"])):
        source, order, line = event["source_id"], event["order_id"], event["line_no"]
        at, quantity = event["dispatched_at"], event["physical_qty"]
        if source == scope["source_id"] and scope["from"] <= at[:10] <= scope["through"] and rule == "running_quantity":
            totals[source, order, line] += quantity
            reported = totals[source, order, line]
        else:
            reported = quantity
        spool.add("supplier_shipment_update", source, event["message_id"], order, line, event["update_no"], at, reported)
