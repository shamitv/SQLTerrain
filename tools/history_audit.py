"""Observe historical exceptions and check ordinary records against source rules."""

from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import lru_cache
from itertools import groupby
from zoneinfo import ZoneInfo

from .verify_reference import RECEIPT, SALE_REFERENCE, amount, columns, grouped, require


SALE_LINE = (*RECEIPT, "line_no")
DAY = timedelta(days=1)
POS_CHANGE = "2016-06-01"


def observation(symptom, source, day, *key):
    return symptom, source, day, tuple(key)


def registered_observations(register):
    return {observation(item["symptom"], item["source"], item["date"], *item["key"])
            for item in register["expected_exceptions"]}


def match_observations(observed, expected):
    missing = sorted(expected - observed)
    unexpected = sorted(observed - expected)
    if missing or unexpected:
        raise ValueError(f"historical exceptions differ: missing {len(missing)} {missing[:5]!r}; "
                         f"unexpected {len(unexpected)} {unexpected[:5]!r}")


def _calendar_days(first, last):
    return (first + offset * DAY for offset in range((last - first).days + 1))


@lru_cache(maxsize=32768)
def _local_day(instant, zone):
    return datetime.fromisoformat(instant).astimezone(ZoneInfo(zone)).date().isoformat()


def _effective(rows, when):
    return [row for row in rows if row["valid_from"] <= when and (row["valid_to"] is None or when < row["valid_to"])]


def _verify_intervals(index, label, *, adjacent=False):
    for key, rows in index.items():
        previous = None
        for row in rows:
            start, end = row["valid_from"], row["valid_to"]
            require(end is None or start < end, f"empty {label} interval for {key}")
            if previous is not None:
                prior_end = previous["valid_to"]
                require(prior_end is not None and prior_end <= start, f"overlapping {label} intervals for {key}")
                if adjacent:
                    require(prior_end == start, f"discontinuous {label} history for {key}")
            previous = row


def _store_receipt_groups(bundle, name):
    return groupby(bundle.records(name), key=lambda row: columns(row, RECEIPT))


def _active(source, trading_day):
    return source["active_from"] <= trading_day and (source["active_through"] is None or trading_day <= source["active_through"])


def _verify_sales(bundle, sources, places, findings):
    coverage = bundle.manifest["coverage"]
    mapping = grouped(bundle.records("product_mapping"), ("source_id", "local_item_code"))
    accounts = {columns(row, ("source_id", "customer_no")): row["opened_on"] for row in bundle.records("customer_account")}
    tiers = grouped(bundle.records("customer_tier_history"), ("source_id", "customer_no"))
    shared_number = bundle.matching("customer_account_mapping", "customer_no", ("4817",))
    _verify_intervals(mapping, "product mapping")
    _verify_intervals(tiers, "tier", adjacent=True)
    for account, intervals in tiers.items():
        day = _local_day(intervals[0]["valid_from"], "America/New_York")
        require(_active(sources[account[0]], day) and accounts[account] <= day, f"tier history precedes its account or source {account}")

    boundary = "2016-06-01T04:00:00.000000Z"
    tutorial = tiers["alder_loyalty", "4817"]
    require([row["tier_name"] for row in _effective(tutorial, "2016-06-01T03:59:59.999999Z")] == ["Silver"],
            "Silver tier should apply immediately before the change")
    require([row["tier_name"] for row in _effective(tutorial, boundary)] == ["Gold"], "the boundary should match exactly one Gold tier")
    ordinary_transitions = sum(len(rows) > 1 for key, rows in tiers.items() if key[1] != "4817")
    require(ordinary_transitions > 0, "no ordinary tier transitions")

    promotions = _store_receipt_groups(bundle, "store_sale_line_promotion")
    promo = next(promotions, None)
    controls = Counter()
    examples = {}
    late_sales = {}
    gross_cutovers = Counter()
    identity_counts = Counter()
    count = 0
    for sale, line_group, tender_group, tax_group in zip(
        bundle.records("store_sale_receipt"), _store_receipt_groups(bundle, "store_sale_line"),
        _store_receipt_groups(bundle, "store_receipt_tender"), _store_receipt_groups(bundle, "store_receipt_tax"), strict=True,
    ):
        count += 1
        key = columns(sale, RECEIPT)
        source, store, till, day, number = key
        require(key == line_group[0] == tender_group[0] == tax_group[0], f"missing receipt lines, tenders, or tax at {key}")
        place = places[store]
        require(coverage["from"] <= day <= coverage["through"] and _active(sources[source], day)
                and place["opened_on"] <= day and (place["closed_on"] is None or day < place["closed_on"])
                and _local_day(sale["sold_at"], place["time_zone"]) == day, f"outside source, store, or trading day at {key}")
        if sale["customer_no"] is not None:
            account = columns(sale, ("customer_source_id", "customer_no"))
            require(accounts[account] <= day and len(_effective(tiers[account], sale["sold_at"])) == 1,
                    f"sale does not have exactly one effective tier at {key}")
            if account[1] == "4817":
                local_matches = _effective(shared_number, sale["sold_at"])
                qualified = [row for row in local_matches if row["source_id"] == account[0]]
                require(len({row["customer_id"] for row in local_matches}) == 2 and len(qualified) == 1,
                        f"account-number collision does not resolve at source grain at {key}")
                identity_counts["receipts"] += 1
                identity_counts["local_number_join_rows"] += len(local_matches)
                identity_counts["qualified_join_rows"] += len(qualified)

        recorded_net = Decimal(0)
        unresolved_amount = False
        retained = {}
        if promo is not None and promo[0] == key:
            retained = {row["line_no"]: row["promotion_code"] for row in promo[1]}
            promo = next(promotions, None)
        for item in line_group[1]:
            raw_item = item["local_item_code"]
            line = item["line_no"]
            matched = _effective(mapping[source, raw_item], day)
            require(len(matched) <= 1 and item["quantity"] > 0, f"ambiguous item mapping or quantity at {key, line}")
            if not matched:
                findings.add(observation("unresolved_sale_item", source, day, store, till, number, line))
            if source == "regional_pos" and (raw_item == "R70108" or (store, till, number) == (3000, "04", "2063")):
                late_sales[number] = matched[0]["sku"] if matched else None

            discount = item["discount_amount"]
            if discount is None:
                findings.add(observation("unknown_line_discount", source, day, store, till, number, line))
                unresolved_amount = True
            else:
                discount = Decimal(discount)
                gross = source == "alder_pos" and day < POS_CHANGE
                recorded_net += Decimal(item["line_amount"]) - (discount if gross else 0)
                if discount and source == "alder_pos":
                    gross_cutovers["before" if gross else "after"] += 1

            if line in retained:
                code = retained.pop(line)
                require(source == "alder_pos" and day < "2013-01-01" and discount is not None,
                        f"promotion field outside the detailed legacy POS scope at {key, line}")
                require(code in ("", "NONE", "SAVE5") and (code != "NONE" or discount == 0)
                        and (code != "SAVE5" or discount == 5 * item["quantity"]), f"promotion code contradicts recorded discount at {key, line}")
                controls[("blank" if code == "" else code, "discounted" if discount else "undiscounted")] += 1
                if (store, till) == (1000, "04"):
                    examples[number] = (code, str(discount))
        require(not retained, f"promotion references a missing line at {key}")
        tax = amount(tax_group[1], "tax_amount")
        tender_net = sum((Decimal(row["settled_amount"]) - Decimal(row["change_amount"]) for row in tender_group[1]), Decimal(0))
        if not unresolved_amount:
            require(tender_net - tax == recorded_net, f"tax-adjusted tender disagrees with source rule at {key}")

    require(promo is None, "unmatched promotion receipt group")
    require(identity_counts == {"receipts": 6, "local_number_join_rows": 12, "qualified_join_rows": 6}, "account collision controls differ")
    require(gross_cutovers.keys() == {"before", "after"}, "missing ordinary cutover evidence")
    require(late_sales == {"1962": None, "2051": None, "2063": "TRV-060", "2096": "APR-040"}, "late item sales do not trace original and later mapping")
    require(examples == {"4172": ("", "5.00"), "4173": ("", "5.00"), "4174": ("", "0.00"),
                         "4175": ("NONE", "0.00"), "4176": ("NONE", "0.00"), "4177": ("SAVE5", "5.00")},
            "legacy promotion controls differ from their independently settled lines")

    imports = list(bundle.records("source_item_import"))
    for row in imports:
        identity = columns(row, ("source_id", "local_item_code"))
        day = _local_day(row["imported_at"], "America/New_York")
        matched = [item["sku"] for item in _effective(mapping[identity], day)]
        require(_active(sources[identity[0]], day), f"item import precedes its source {identity}")
        if row["sku"] is None:
            findings.add(observation("unresolved_item_import", identity[0], day, identity[1], row["imported_at"]))
            require(not matched, f"an unresolved import already had a mapping {identity}")
        else:
            require(matched == [row["sku"]], f"item import match disagrees with mapping {identity}")
    require([(row["imported_at"], row["sku"]) for row in imports if row["local_item_code"] == "R70108"] ==
            [("2018-03-29T13:00:00.000000Z", None), ("2018-04-02T13:00:00.000000Z", "APR-040")], "raw item import history differs")
    return {"store_receipts_checked": count, "ordinary_tier_transitions": ordinary_transitions, "tier_at_boundary": "Gold",
            "retained_promotion_codes": {f"{code} {discount}": total for (code, discount), total in sorted(controls.items())},
            "late_item_sales": late_sales, "account_collision": dict(identity_counts)}


def _verify_nightly(bundle, places, findings):
    horizon = date.fromisoformat(bundle.manifest["coverage"]["through"])
    panel_size = {"small": 4, "full": 8}[bundle.manifest["profile"]]
    monthly = Counter()
    months_by_opening = {}
    for (store, sku), rows in groupby(bundle.records("store_inventory_monthly"), key=lambda row: columns(row, ("store_id", "sku"))):
        if (store, sku) == (17, "KTL-100"):
            continue
        opening = date.fromisoformat(places[store]["opened_on"])
        if opening not in months_by_opening:
            months_by_opening[opening] = {str(day) for day in _calendar_days(opening, horizon) if (day + DAY).month != day.month}
        require({row["count_date"] for row in rows} == months_by_opening[opening], f"monthly count coverage differs for {store}/{sku}")
        monthly[store, sku] += 1
    expected_stores = {identity for identity, row in places.items() if row["location_type"] == "store"}
    require(Counter(store for store, _ in monthly) == Counter(dict.fromkeys(expected_stores, panel_size)), "monitored stock panel size differs")

    missing = Counter()
    daily = set()
    days_by_feed = {}
    for (store, sku), rows in groupby(bundle.records("store_inventory_daily"), key=lambda row: columns(row, ("store_id", "sku"))):
        if (store, sku) == (17, "KTL-100"):
            continue
        feed = places[store]["stock_feed_from"]
        require(feed is not None and (store, sku) in monthly, f"daily records outside a monitored source {store}/{sku}")
        if feed not in days_by_feed:
            days_by_feed[feed] = {str(day) for day in _calendar_days(date.fromisoformat(feed), horizon)}
        days = {row["trading_date"] for row in rows}
        require(days <= days_by_feed[feed], f"observation outside the daily feed window {store}/{sku}")
        for day in days_by_feed[feed] - days:
            missing[store, day] += 1
        daily.add((store, sku))
    require(daily == monthly.keys(), "a monitored store item has no daily records")
    for (store, day), count in missing.items():
        symptom = "missing_store_close" if count == panel_size else "partial_store_close"
        findings.add(observation(symptom, "store_inventory_daily", day, store))
    return {"monitored_store_items": len(daily), "observed_outages": sum(count == panel_size for count in missing.values())}


def _verify_returns(bundle, sources, places, coverage):
    lines = groupby(bundle.records("return_line"), key=lambda row: row["return_id"])
    counts = Counter()
    for header, (return_id, items) in zip(bundle.records("return_header"), lines, strict=True):
        place = places[header["location_id"]]
        day = _local_day(header["returned_at"], place["time_zone"])
        require(header["return_id"] == return_id and coverage["from"] <= day <= coverage["through"]
                and _active(sources[header["source_id"]], day) and place["opened_on"] <= day
                and (place["closed_on"] is None or day < place["closed_on"]), f"return outside its source or location {return_id}")
        for item in items:
            store_line = columns(item, (*SALE_REFERENCE, "sale_line_no"))
            web_line = columns(item, ("web_order_id", "web_order_line_no"))
            from_store = None not in store_line and web_line == (None, None)
            from_web = None not in web_line and all(field is None for field in store_line)
            require((from_store or from_web) and item["returned_qty"] > 0, f"return must link to one original line {return_id}")
            if from_web:
                require(day >= "2020-01-01", f"web return predates store counter coverage {return_id}")
            counts["web" if from_web else "store"] += 1
    require(counts["web"] > 0 and counts["store"] > 0, "both return channels need observed records")
    return dict(counts)


def verify_common_history(bundle):
    coverage = bundle.manifest["coverage"]
    sources = {row["source_id"]: row for row in bundle.records("source_system")}
    places = {row["location_id"]: row for row in bundle.records("location")}
    findings = set()
    sales = _verify_sales(bundle, sources, places, findings)
    stock = _verify_nightly(bundle, places, findings)

    web_orders = 0
    for row in bundle.records("web_order"):
        day = _local_day(row["placed_at"], "America/New_York")
        require(coverage["from"] <= day <= coverage["through"] and _active(sources[row["source_id"]], day),
                f"web order outside source coverage {row['web_order_id']}")
        web_orders += 1
    periods = {row["period_id"]: row for row in bundle.records("accounting_period")}
    postings = groupby(bundle.records("ledger_line"), key=lambda row: row["entry_id"])
    journals = 0
    for row, (entry, lines) in zip(bundle.records("ledger_entry"), postings, strict=True):
        period = periods[row["period_id"]]
        day = row["posting_date"]
        require(row["entry_id"] == entry and coverage["from"] <= day <= coverage["through"] and period["starts_on"] <= day < period["ends_before"]
                and _active(sources[row["source_id"]], day)
                and _local_day(row["posted_at"], "America/New_York") == day, f"posting outside its period or source {row['entry_id']}")
        posting = list(lines)
        require(amount(posting, "debit_amount") == amount(posting, "credit_amount"), f"unbalanced journal {entry}")
        journals += 1
    returns = _verify_returns(bundle, sources, places, coverage)
    return findings, {**sales, **stock, "web_orders_checked": web_orders, "balanced_journals_checked": journals,
                      "return_lines_by_channel": returns}
