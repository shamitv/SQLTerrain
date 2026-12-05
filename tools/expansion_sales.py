"""Generate selling, account, and raw regional reporting records."""

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from .expansion_rows import RECEIPT_KEY, at, day_after, key, later


BATCH_SOURCE = "regional_sales_batch"
STREAM_SOURCE = "regional_sales_stream"
REGIONAL_ISSUER = "regional_pos"
REGIONAL_STORE = 3000
MIGRATION_FROM = "2022-05-02"
STREAM_FROM = "2022-05-16"
BATCH_THROUGH = "2022-05-29"
MIGRATION_THROUGH = "2022-06-12"


def retail_sale(data, tag, receipt, item, sku):
    add = data.once
    business = key(receipt, RECEIPT_KEY)
    source, store, till, day, _ = business
    opened, sold_at = at(day, 8), receipt["sold_at"]
    register, session = f"REG-{store}-{till}", f"DAY-{store}-{till}-{day}"
    area = f"SA-{store}-SHOP"
    add("store_register", register, store, source, till)
    add("register_session", session, register, day, opened)
    add("register_session_close", session, at(day, 20), "closed")
    add("register_receipt_issue", *business, session, sold_at)
    add("receipt_print_event", f"RP-{tag}", *business, sold_at, "paper")
    add("sale_service_area", area, store, "Shop floor")
    add("receipt_service_area_assignment", f"SA-{tag}", area, *business)

    book, version = f"PB-{store}", f"PB-{store}-{day}"
    discount = Decimal(item["discount_amount"])
    recorded = Decimal(item["line_amount"])
    gross = recorded if source == "alder_pos" and day < "2016-06-01" else recorded + discount
    unit_price = f'{gross / item["quantity"]:.2f}'
    add("price_book", book, store, receipt["currency"], "Regular store retail")
    add("price_book_version", version, book, day, day_after(day, 1))
    add("price_book_item", version, sku, unit_price)
    add("store_sale_line_price", *business, item["line_no"], version, sku, unit_price)

    offer = f"CM-{tag}"
    add("sales_campaign", offer, store, day, day_after(day, 1), "Register offer")
    add("sales_campaign_item", offer, sku, f'{discount / item["quantity"]:.2f}')
    add("sales_campaign_approval", f"CP-{offer}", offer, day, "Merchandising manager")
    add("sales_campaign_placement", f"PL-{offer}", offer, area, day)


def web_checkout(data, order, *, pickup=False):
    add = data.once
    order_id, placed = order["web_order_id"], order["placed_at"]
    checkout = f"CO-{order_id}"
    add("web_checkout", checkout, order_id, later(placed, -5), "web browser")
    for line in data.records("web_order_line", (order_id,)):
        add("web_checkout_line", checkout, line["line_no"], order_id, line["sku"], line["ordered_qty"])
    add("web_checkout_contact", checkout, "US", "NY")
    add("web_checkout_delivery_option", checkout, 1, "collect" if pickup else "standard parcel", later(placed, -1))
    add("web_order_confirmation", f"OC-{order_id}", order_id, later(placed, 1), "email")
    add("web_order_status_event", f"OS-{order_id}-1", order_id, "accepted", placed)


def _active_version(data, table, prefix, instant):
    matches = [row for row in data.records(table, prefix) if row["valid_from"] <= instant
               and (row["valid_to"] is None or instant < row["valid_to"])]
    if len(matches) != 1:
        raise ValueError(f"expected one effective {table} row for {prefix}")
    return matches[0]


def _customer(data, receipt, statements):
    add = data.once
    sold_at, day = receipt["sold_at"], receipt["trading_date"]
    scope = key(receipt, RECEIPT_KEY)
    source, number = receipt["customer_source_id"], receipt["customer_no"]
    account = data.one("customer_account", source, number)
    customer = _active_version(data, "customer_account_mapping", (source, number), sold_at)["customer_id"]
    tier = _active_version(data, "customer_tier_history", (source, number), sold_at)["tier_name"]
    opened = account["opened_on"]
    contact, address = f"CT-{customer}", f"AD-{customer}"
    add("customer_profile", customer, "en", opened)
    add("customer_name", f"NM-{customer}", customer, opened, ("Riley", "Morgan", "Avery")[customer % 3], "Sample")
    add("customer_contact", contact, customer, "email", f"member-{customer}@customer.example")
    add("customer_contact_verification", f"CV-{customer}", contact, at(opened, 12), "email confirmation")
    add("customer_address", address, customer, "Albany" if source == "regional_loyalty" else "Yonkers", "NY", "US")
    add("customer_address_usage", address, "delivery", opened)
    add("customer_identity_review", f"IR-{source}-{number}", customer, source, number, at(opened, 13), "matched")
    add("contact_permission_type", "EMAIL", "Email offers")
    add("contact_permission_type", "SMS", "Text message offers")
    add("customer_contact_preference", customer, "EMAIL", "email")
    add("customer_consent_event", f"CE-{customer}", customer, "EMAIL", at(opened, 12), True)
    add("contact_suppression", f"CS-{customer}", customer, "SMS", at(opened, 12), "Channel unavailable")

    program = "REG-REWARDS" if source == "regional_loyalty" else "ALDER-REWARDS"
    start = "2013-01-01" if source == "regional_loyalty" else "2009-01-01"
    add("loyalty_program", program, source, "Regional Rewards" if source == "regional_loyalty" else "Alder Rewards")
    add("loyalty_membership", program, source, number, opened)
    add("loyalty_tier_rule", program, tier, start, 500 if tier in ("Gold", "Preferred") else 0)
    sale_id = "-".join(map(str, scope[1:]))
    tills = data.records("store_receipt_tender", scope)
    settled = sum(Decimal(row["settled_amount"]) - Decimal(row["change_amount"]) for row in tills)
    points = max(5, int(settled))
    award, reward = f"AW-{sale_id}", f"RW-{program}"
    add("loyalty_points_award", award, program, source, number, *scope, points)
    add("loyalty_reward", reward, program, "Reusable shopping bag", 5)
    redemption = f"RD-{sale_id}"
    add("loyalty_reward_redemption", redemption, reward, award, later(sold_at, 2), 5)
    add("loyalty_reward_delivery", f"LV-{sale_id}", redemption, later(sold_at, 3), "store counter")
    add("loyalty_tier_assessment", f"TA-{sale_id}", program, source, number, sold_at, tier)
    statement = statements[(program, source, number, day)]
    statement[0] += points
    statement[1] += 5


def loyalty(data):
    statements = defaultdict(lambda: [0, 0])
    for year, store, source in ((2012, 1000, "alder_pos"), (2019, 3000, "regional_pos"), (2023, 3000, "regional_pos")):
        rows = data.records("store_sale_receipt", (source, store, "03"), start=f"{year}-01-01", through=f"{year}-12-31")
        selected = 0
        for receipt in rows:
            if receipt["customer_no"] is not None:
                _customer(data, receipt, statements)
                selected += 1
                if selected == data.count:
                    break
    for (program, source, account, day), (earned, used) in statements.items():
        data.once("loyalty_points_statement", f"LS-{program}-{account}-{day}", program, source, account, day, earned, used)


def regional_reports(data):
    add = data.once
    add("source_system", BATCH_SOURCE, "Regional nightly sales files", MIGRATION_FROM, day_after(BATCH_THROUGH, 1))
    add("source_system", STREAM_SOURCE, "Regional stream checkpoints", STREAM_FROM, day_after(MIGRATION_THROUGH, 1))
    offsets = defaultdict(int)
    rows = data.records("store_sale_line", (REGIONAL_ISSUER, REGIONAL_STORE, "03"), start=MIGRATION_FROM, through=MIGRATION_THROUGH)
    for line in rows:
        day = date.fromisoformat(line["trading_date"])
        monday = day - timedelta(days=day.weekday())
        load_at = at(str(monday + timedelta(days=7)), 3)
        recorded = (*key(line, RECEIPT_KEY), *key(line, ("line_no", "local_item_code", "quantity", "line_amount", "discount_amount")))
        if str(day) <= BATCH_THROUGH:
            batch = f"RF-{REGIONAL_STORE}-{monday}"
            add("regional_pos_feed_file", batch, BATCH_SOURCE, load_at)
            offsets[batch] += 1
            add("regional_pos_feed_file_line", batch, offsets[batch], *recorded)
        if str(day) >= STREAM_FROM:
            batch = f"SB-{REGIONAL_STORE}-{monday}"
            add("regional_pos_stream_batch", batch, STREAM_SOURCE, load_at)
            offsets[batch] += 1
            add("regional_pos_stream_line", batch, offsets[batch], *recorded)
