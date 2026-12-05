"""Emit connected Phase 3 observations outside the protected tutorial."""

from datetime import date, datetime, timedelta

from .reference_population import NO_SALE_LINE, local_instant, money, sales_tax


def _time(day, hour):
    return local_instant(date.fromisoformat(day), hour)


def _arrivals(add, dispatches):
    for event in dispatches:
        dispatched = datetime.fromisoformat(event["dispatched_at"])
        arrived = (dispatched + timedelta(minutes=5)).isoformat(timespec="microseconds").replace("+00:00", "Z")
        add("supplier_shipment_update_arrival", event["source_id"], f'AR-{event["message_id"]}', event["message_id"], arrived)
    add("supplier_shipment_update_arrival", "north_freight", "AR-210712-1730", "MSG-2107-01-1", "2021-07-12T15:00:00.000000Z")


def _store_receipt(add, source, store, day, number, item, gross, discount, promotion=None):
    key = (source, store, "04", day, number)
    at = _time(day, 13)
    net = gross - discount
    tax = sales_tax(net)
    add("store_sale_receipt", *key, at, None, None, "USD")
    add("store_sale_line", *key, 1, item, 1, money(gross if source == "alder_pos" else net), money(discount))
    add("store_receipt_tax", *key, 1, money(tax))
    add("store_receipt_tender", *key, 1, "card", at, money(net + tax), "0.00")
    if promotion is not None:
        add("store_sale_line_promotion", *key, 1, promotion)


def _item_imports(add):
    source = "regional_pos"
    raw_item = "R70108"
    add("source_item", source, raw_item)
    add("source_item_import", source, raw_item, "2018-03-29T13:00:00.000000Z", None)
    add("source_item_import", source, raw_item, "2018-04-02T13:00:00.000000Z", "APR-040")
    add("source_item_import", source, "R202", "2018-03-29T13:00:00.000000Z", "TRV-060")
    add("product_mapping", source, raw_item, "2018-04-02", None, "APR-040")
    for day, receipt, code in (
        ("2018-03-29", "1962", raw_item), ("2018-03-31", "2051", raw_item),
        ("2018-03-31", "2063", "R202"), ("2018-04-02", "2096", raw_item),
    ):
        _store_receipt(add, source, 3000, day, receipt, code, 2200, 0)


def _legacy_promotions(add):
    for day, receipt, code, discount in (
        ("2011-05-09", "4172", "", 500), ("2011-05-10", "4173", "", 500),
        ("2011-05-11", "4174", "", 0), ("2011-05-12", "4175", "NONE", 0),
        ("2011-05-13", "4176", "NONE", 0), ("2011-05-14", "4177", "SAVE5", 500),
    ):
        _store_receipt(add, "alder_pos", 1000, day, receipt, "A202", 4000, discount, code)


def _journal(add, entry, day, debit, credit, amount, refund=None):
    add("ledger_entry", entry, day[:7], day, _time(day, 17), "alder_finance", "USD", refund, *NO_SALE_LINE[:5])
    add("ledger_line", entry, 1, debit, money(amount), "0.00")
    add("ledger_line", entry, 2, credit, "0.00", money(amount))


def _collections_and_return(add):
    store, lot, sku = 3000, "LT-220413-18", "APR-040"
    purchase, received = "PO-220412-18", "GR-220413-18"
    delivery = _time("2022-04-13", 8)
    add("purchase_order", purchase, 52, store, "2022-04-12", "USD")
    add("purchase_order_line", purchase, 1, sku, 6, "closed", "20.00")
    add("stock_lot", lot, sku)
    add("goods_receipt", received, store, delivery)
    add("goods_receipt_line", received, 1, purchase, 1, lot, 6)
    add("stock_movement", "MV-220413-18-01", store, lot, delivery, 6, received, 1, *NO_SALE_LINE, None, None)
    for day, number, quantity, collects in (
        ("2022-04-14", "220414-18", 2, True), ("2022-04-15", "220415-22", 1, True),
        ("2022-04-16", "220416-04", 2, False),
    ):
        order, reservation = f"WB-{number}", f"RS-{number}"
        add("web_order", order, "web_shop", _time(day, 9), None, None, "USD")
        add("web_order_line", order, 1, sku, quantity, money(quantity * 4000))
        add("web_order_reservation", reservation, order, 1, store, _time(day, 10), quantity)
        if collects:
            issue, collected = f"MV-{number}-02", _time(day, 15)
            add("stock_movement", issue, store, lot, collected, -quantity, None, None, *NO_SALE_LINE, None, None)
            add("web_order_pickup", f"PU-{number}", reservation, collected, quantity, issue)
            _journal(add, f"JE-{number}", day, "web_receivable", "merchandise_sales", quantity * 4000)

    returned, refund = "RT-220420-08", "RF-220420-08"
    day = "2022-04-20"
    at = _time(day, 10)
    add("return_header", returned, "alder_pos", 1000, at)
    add("return_line", returned, 1, 1, *NO_SALE_LINE, "WB-220414-18", 1)
    add("stock_movement", "MV-220420-08-03", 1000, lot, at, 1, None, None, *NO_SALE_LINE, returned, 1)
    add("refund", refund, returned, at, "40.00", "USD")
    _journal(add, "JE-220420-08", day, "sales_returns", "web_receivable", 4000, refund)


def emit_history_examples(add, dispatches):
    _arrivals(add, dispatches)
    _item_imports(add)
    _legacy_promotions(add)
    _collections_and_return(add)
