"""Populate the three domain-expansion waves from the freshly seeded history."""

from .expansion_fulfillment import TenderClearing, collections, foundation_finance, outbound, payable, returns, settle_refund
from .expansion_rows import ExpansionRows
from .expansion_sales import loyalty, regional_reports, retail_sale, web_checkout
from .expansion_supply import merchandise, purchase, store_replenishment


def emit_expansion(spool, profile, progress):
    data = ExpansionRows(spool, profile)
    progress("Expanding merchandise, supply, and retail records")
    foundation_finance(data)
    clearing = TenderClearing(data)
    for tag, receipt, item, sku, receiving in data.sale_cohorts():
        assortment = merchandise(data, receipt, sku)
        order, line = purchase(data, (receiving,))
        payable(data, order, line, (receiving,))
        store_replenishment(data, tag, assortment, sku, receipt)
        retail_sale(data, tag, receipt, item, sku)
        clearing.receive(tag, receipt)
    split = tuple(data.one("goods_receipt_line", f"GR-210809-D06-{index}", 1) for index in (1, 2))
    order, line = purchase(data, split)
    payable(data, order, line, split)
    clearing.reconcile()

    progress("Expanding sales feeds and customer history")
    loyalty(data)
    regional_reports(data)

    progress("Expanding fulfillment and refund settlements")
    for order in data.web_cohorts():
        web_checkout(data, order)
        outbound(data, order)
    for order_id, shipments in (("WB-210402-01", ("SH-210403-01", "SH-210404-01")),
                                ("WB-210402-02", ("SH-210403-02",))):
        order = data.one("web_order", order_id)
        web_checkout(data, order)
        outbound(data, order, shipments)
    for reservation in data.records("web_order_reservation"):
        web_checkout(data, data.one("web_order", reservation["web_order_id"]), pickup=True)
    collections(data)
    returns(data)
    settle_refund(data, "RF-160610-01", "JE-160610-01")
    settle_refund(data, "RF-220420-08", "JE-220420-08")
