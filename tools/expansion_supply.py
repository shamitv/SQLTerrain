"""Generate linked merchandise, supplier, and stock-management records."""

from .expansion_rows import at, day_after, later


def merchandise(data, sold, sku):
    add = data.once
    day, store = sold["trading_date"], sold["store_id"]
    product = data.one("product", sku)
    kind = int(sku.partition("-")[-1]) % 3
    category, subcategory = (("Cookware", "Preparation"), ("Tableware", "Serving"), ("Textiles", "Home linen"))[kind]
    add("merchandise_department", "HOME", "Homewares")
    add("merchandise_category", f"C{kind}", "HOME", category)
    add("merchandise_subcategory", f"SC{kind}", f"C{kind}", subcategory)
    add("product_brand", "ALDER", "Alder House")
    add("brand_market", "ALDER", "US", "United States")
    collection, style = f"COL-{day[:4]}", f"ST-{sku}"
    add("product_collection", collection, f"Alder House {day[:4]} core range", f"{day[:4]}-01-01")
    add("product_style", style, "ALDER", f"SC{kind}", product["product_name"])
    add("product_variant", sku, style, product["product_name"].split()[0])
    add("product_collection_item", collection, sku, f"{day[:4]}-01-01")
    add("product_market_listing", sku, "US", "2002-01-01")

    pack = f"PK-{sku}"
    add("product_unit", "EA", "Each")
    add("product_pack", pack, sku, 12, "EA")
    add("product_pack_dimension", pack, 300 + 25 * kind, 220, 140)
    add("product_pack_weight", pack, 1800 + 600 * kind, 1950 + 600 * kind)
    material, name = (("STEEL", "Stainless steel"), ("CERAMIC", "Ceramic"), ("COTTON", "Cotton"))[kind]
    add("product_material", material, name)
    add("product_material_component", sku, 1, material, 100)
    add("product_origin_declaration", sku, "2002-01-01", ("US", "PT", "IN")[kind])
    add("product_safety_review", f"QA-{sku}", sku, "2002-01-01", "approved")

    assortment = f"AS-{store}-{day}"
    add("assortment", assortment, store, day, "Store homewares range")
    add("assortment_item", assortment, sku, day)
    add("store_range_review", f"RR-{assortment}-{sku}", assortment, sku, day, "retain")
    add("shelf_label", f"SL-{assortment}-{sku}", assortment, sku, day, product["product_name"])
    add("product_catalog_listing", f"CL-{collection}-{sku}", sku, f"{day[:4]}-01-01", product["product_name"])
    add("product_lifecycle_event", f"LC-{sku}", sku, "2002-01-01", "introduced")
    alternate = "AH-00001" if sku != "AH-00001" else "AH-00002"
    add("product_substitute", sku, alternate, "2002-01-01", "Comparable article in the core range")
    add("product_display_assignment", f"DA-{assortment}-{sku}", assortment, sku, day, f"{category} display")
    return assortment


def purchase(data, receiving):
    add = data.once
    order, line_no = receiving[0]["order_id"], receiving[0]["order_line_no"]
    header = data.one("purchase_order", order)
    line = data.one("purchase_order_line", order, line_no)
    sku, supplier = line["sku"], header["supplier_id"]
    destination, ordered, cost = header["destination_id"], header["ordered_on"], line["unit_cost"]
    article = f"SI-{supplier}-{sku}"
    case = f"{order}-{line_no}"
    site, agreement, quote = f"SITE-{supplier}", f"AGR-{supplier}", f"QT-{case}"
    add("supplier_site", site, supplier, "Newark" if supplier % 2 else "Edison", "US")
    add("supplier_contact", f"CT-{site}", site, "Dispatch desk", f"dispatch-{supplier}@supplier.example")
    add("supplier_qualification", f"SQ-{site}", site, "2002-01-01", "approved")
    add("supplier_agreement", agreement, site, "2002-01-01", "USD")
    add("supplier_agreement_term", agreement, "PAYMENT_DUE", 30)
    add("supplier_lead_time", site, destination, 5)
    add("supplier_service_review", f"SR-{case}", site, destination, ordered, 4)
    add("supplier_item", article, supplier, sku, f"{supplier}-{sku}")
    add("supplier_item_pack", article, "CASE", 12)
    add("supplier_item_quote", quote, article, ordered, cost, "USD")
    add("supplier_cost_break", quote, 12, cost)
    add("supplier_item_approval", f"AP-{quote}", quote, ordered, "approved")
    release = f"PR-{order}"
    add("purchase_order_release", release, order, ordered, "Buyer")
    add("purchase_order_confirmation", f"PC-{release}", release, ordered, day_after(ordered, 5))
    revision = f"RV-{case}"
    add("purchase_order_revision", revision, order, ordered, "Confirm receiving instructions")
    add("purchase_order_revision_line", revision, order, line_no, line["ordered_qty"])
    for inbound in receiving:
        receipt_id, receipt_line = inbound["receiving_id"], inbound["line_no"]
        receipt = data.one("goods_receipt", receipt_id)
        arrived, qty = receipt["received_at"], inbound["received_qty"]
        notice, appointment = f"AN-{receipt_id}", f"RA-{receipt_id}"
        add("inbound_delivery_notice", notice, order, destination, at(ordered, 6))
        add("inbound_delivery_notice_line", notice, receipt_line, order, line_no, qty)
        add("receiving_appointment", appointment, notice, arrived, "R1")
        add("receiving_check_in", f"RC-{receipt_id}", appointment, receipt_id, arrived)
        inspection = f"RI-{receipt_id}-{receipt_line}"
        add("receiving_inspection", inspection, receipt_id, receipt_line, qty, arrived)
        # Retain the initial tally only where it required a correction.
        if qty >= 2:
            variance = f"RV-{inspection}"
            add("receiving_count_variance", variance, inspection, qty - 1, qty)
            add("receiving_variance_resolution", f"RS-{variance}", variance, later(arrived, 1), "Signed recount accepted")
        inventory(data, inbound, destination)
    return header, line


def inventory(data, received, location):
    add = data.once
    lot, receipt_id = received["lot_id"], received["receiving_id"]
    qty = received["received_qty"]
    arrived = data.one("goods_receipt", receipt_id)["received_at"]
    zone, aisle, bin_id = f"ZN-{location}", f"AI-{location}-R", f"BN-{location}-{lot}"
    add("storage_zone", zone, location, "Receiving and reserve")
    add("storage_aisle", aisle, zone, "R")
    add("storage_bin", bin_id, aisle, "Reserve", max(48, qty))
    add("storage_bin_profile", f"BP-{bin_id}", bin_id, "Dry goods", 4)
    if data.one("location", location)["location_type"] == "store":
        add("store_display_zone", f"DZ-{location}", location, "Merchandise staging")
    add("receiving_door", f"DO-{location}", location, "R1")
    add("lot_receiving_label", f"LL-{lot}", lot, receipt_id, f"LOT-{lot.removeprefix('LT-')}")
    add("stock_putaway", f"PUT-{lot}", lot, bin_id, receipt_id, qty, later(arrived, 5))
    add("lot_condition_review", f"LC-{lot}", lot, later(arrived, 10), "saleable")
    hold = f"HL-{lot}"
    add("inventory_hold", hold, lot, later(arrived, 3), "Initial condition check")
    add("inventory_hold_release", f"HR-{lot}", hold, later(arrived, 10), qty)
    add("inventory_availability_observation", bin_id, lot, later(arrived, 20), qty)
    session, task, observed, recount, adjustment = (f"{prefix}-{lot}" for prefix in ("CS", "CT", "CO", "CR", "CA"))
    add("stock_count_session", session, location, later(arrived, 12), "Receiving check")
    add("stock_count_task", task, session, bin_id, lot)
    add("stock_count_observation", observed, task, qty - 1, later(arrived, 13))
    add("stock_count_recount", recount, task, qty, later(arrived, 15))
    add("stock_count_adjustment", adjustment, observed, recount, qty)
    add("stock_count_signoff", f"SG-{lot}", session, adjustment, later(arrived, 17))


def store_replenishment(data, tag, assortment, sku, sold):
    add = data.once
    store, day = sold["store_id"], sold["trading_date"]
    policy = f"RP-{assortment}-{sku}"
    add("replenishment_policy", policy, assortment, sku, 3, 12)
    add("replenishment_review", f"PR-{tag}", policy, day, 6)
    transfer = f"TR-{tag}"
    other = 1001 if store == 1000 else 1000
    add("stock_transfer_request", transfer, other, store, day)
    add("stock_transfer_request_line", transfer, 1, sku, 6)
    add("stock_transfer_approval", f"TA-{tag}", transfer, "scheduled", day_after(day, 2))
