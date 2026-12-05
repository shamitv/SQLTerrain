"""Generate ordinary retail activity from the v1 population recipe."""

from bisect import bisect_right
from collections import Counter, defaultdict, deque
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from functools import lru_cache
from hashlib import sha256
import json
from zoneinfo import ZoneInfo


DAY = timedelta(days=1)
WEEK = timedelta(days=7)
ZONE = ZoneInfo("America/New_York")
NO_SALE_LINE = (None,) * 6
CUTOVER = date(2016, 6, 1)
WEB_LAUNCH = date(2011, 1, 1)
MULTI_SITE = date(2020, 1, 1)
CENTRE = 101
MISSED_NIGHTLY_FEEDS = {(17, date(2016, 6, 2))}


@lru_cache(maxsize=16384)
def local_instant(day, hour, minute=0):
    value = datetime(day.year, day.month, day.day, hour, minute, tzinfo=ZONE)
    return value.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def money(cents):
    return f"{cents // 100}.{cents % 100:02}"


def sales_tax(cents):
    return (cents * 8 + 50) // 100


def dates(start, end):
    return (start + timedelta(days=offset) for offset in range((end - start).days + 1))


def received_nightly_feed(store_id, trading_day):
    return (store_id, trading_day) not in MISSED_NIGHTLY_FEEDS


class Draws:
    def __init__(self, seed):
        self.seed = seed

    def value(self, namespace, key, label):
        raw = json.dumps([self.seed, namespace, key, label], ensure_ascii=False, separators=(",", ":")).encode()
        return int.from_bytes(sha256(raw).digest()[:8], "big")

    def index(self, namespace, key, label, size):
        return self.value(namespace, key, label) * size >> 64

    def round(self, numerator, denominator, namespace, key):
        whole, remainder = divmod(numerator, denominator)
        if remainder and self.value(namespace, key, "round") * denominator < remainder << 64:
            return whole + 1
        return whole

    def weighted_day(self, days, weights, namespace, key):
        index = self.index(namespace, key, "day", sum(weights))
        for day, weight in zip(days, weights, strict=True):
            if index < weight:
                return day
            index -= weight
        raise ValueError("day draw has no eligible day")


@dataclass(frozen=True)
class Store:
    number: int
    source: str
    opened: date
    feed: date
    assortment: tuple
    panel: tuple


@dataclass(frozen=True)
class Sale:
    store: Store
    day: date
    number: str
    sold_at: str
    account: tuple
    items: tuple
    cash: bool
    returned: bool

    @property
    def key(self):
        return self.store.source, self.store.number, "03", str(self.day), self.number


@dataclass(frozen=True)
class WebOrder:
    number: str
    day: date
    sku: str
    price: int
    account: tuple
    allocations: tuple


class Inventory:
    def __init__(self):
        self.lots = defaultdict(deque)
        self.quantities = Counter()

    def receive(self, location, sku, lot, quantity):
        key = location, sku
        self.lots[key].append((lot, quantity))
        self.quantities[key] += quantity

    def take(self, location, sku, quantity):
        key = location, sku
        if self.quantities[key] < quantity:
            raise ValueError(f"insufficient stock for {location}/{sku}")
        self.quantities[key] -= quantity
        lots = self.lots[key]
        while quantity:
            lot, available = lots.popleft()
            taken = min(quantity, available)
            if taken < available:
                lots.appendleft((lot, available - taken))
            quantity -= taken
            yield lot, taken


class RetailHistory:
    def __init__(self, spool, recipe, profile, seed, reserved, *, historical=False):
        self.add = spool.add
        self.historical = historical
        self.draws = Draws(seed)
        self.recipe = recipe
        self.profile = recipe["profiles"][profile]
        self.panel_size = {"small": 4, "full": 8}[profile]
        self.start = date.fromisoformat(recipe["coverage"]["from"])
        self.end = date.fromisoformat(recipe["coverage"]["through"])
        self.stock = Inventory()
        self.returns = defaultdict(list)
        self.products = {}
        self.accounts = defaultdict(list)
        self.account_starts = {}
        self.stores = []
        self.reserved = reserved
        self.openings = {CENTRE: WEB_LAUNCH}

    def populate(self, progress):
        self._reference_rows()
        week_start = self.start - timedelta(days=self.start.weekday())
        while week_start <= self.end:
            if week_start.day <= 7 and week_start.month == 1 and week_start.year in (2002, 2009, 2015, 2020):
                progress(f"Generating ordinary activity from {week_start.year}")
            self._week(week_start)
            week_start += WEEK

    def _reference_rows(self):
        supplier_ids = [row["supplier_id"] for row in self.reserved["supplier"]]
        for number in range(self.profile["supplier_count"] - len(supplier_ids)):
            supplier = 10000 + number
            self.add("supplier", supplier, f"Alder Trading Supplier {number + 1:03}")
            supplier_ids.append(supplier)
        categories = ("kitchen utensil", "side plate", "tea towel", "trivet", "mixing bowl", "storage jar", "table mat", "serving tray")
        colors = ("Ivory", "Slate", "Olive", "Indigo", "Sand", "Stone", "Copper", "Pewter")
        for number in range(1, self.profile["sku_count"] - len(self.reserved["product"]) + 1):
            sku = f"AH-{number:05}"
            coordinate = (sku,)
            category = categories[self.draws.index("product", coordinate, "category", len(categories))]
            color = colors[self.draws.index("product", coordinate, "color", len(colors))]
            price = 1500 + self.draws.index("product", coordinate, "price", 600) * 25
            supplier = supplier_ids[self.draws.index("product", coordinate, "supplier", len(supplier_ids))]
            self.products[sku] = price, supplier
            self.add("product", sku, f"{color} {category} {number:05}", "each")
            for source, prefix, start in (("alder_pos", "A", "2002-01-01"), ("regional_pos", "R", "2018-01-01")):
                code = prefix + sku[3:]
                self.add("source_item", source, code)
                self.add("product_mapping", source, code, start, None, sku)
        self.skus = tuple(self.products)

        witnesses = {date(2009, 1, 1): 17, date(2018, 1, 1): 24}
        for cohort_no, (cohort, count) in enumerate(zip(self.recipe["store_cohorts"], self.profile["store_counts_by_cohort"], strict=True)):
            opened = date.fromisoformat(cohort["opens_on"])
            source = cohort["source_id"]
            witness = witnesses.get(opened)
            numbers = ([witness] if witness else []) + [1000 * (cohort_no + 1) + i for i in range(count - bool(witness))]
            for number in numbers:
                feed = date(2014, 1, 1) if number == 17 else max(date(2009, 1, 1), opened)
                self.openings[number] = opened
                if number != witness:
                    name = "Alder House" if source == "alder_pos" else "Regional Housewares"
                    self.add("location", number, f"{name} {number}", "store", ZONE.key, str(opened), None, str(feed))
                size = self.profile["assortment_skus_per_store"] - (number == 17)
                ranked = sorted(self.skus, key=lambda sku: (self.draws.value("assortment", (number, sku), "rank"), sku))
                assortment = tuple(ranked[:size])
                self.stores.append(Store(number, source, opened, feed, assortment, assortment[:self.panel_size]))
        self.stores.sort(key=lambda store: (store.opened, store.number))

        for number in range(self.profile["customer_count"] - len(self.reserved["customer"])):
            customer = number + 100000
            regional = number % 5 == 0
            source = "regional_loyalty" if regional else "alder_loyalty"
            first = date(2013, 1, 1) if regional else date(2009, 1, 1)
            opened = first + timedelta(days=self.draws.index("account", (customer,), "start", 3650))
            account = str(customer)
            valid_from = local_instant(opened, 0)
            self.accounts[source].append((opened, account))
            self.add("customer", customer)
            self.add("customer_account", source, account, str(opened))
            self.add("customer_account_mapping", source, account, valid_from, None, customer)
            tier = "Standard" if regional else "Silver"
            change = opened + timedelta(days=365)
            if self.historical and customer % 7 == 0 and change <= self.end:
                boundary = local_instant(change, 0)
                self.add("customer_tier_history", source, account, valid_from, boundary, tier)
                self.add("customer_tier_history", source, account, boundary, None, "Preferred" if regional else "Gold")
            else:
                self.add("customer_tier_history", source, account, valid_from, None, tier)
        for source, accounts in self.accounts.items():
            accounts.sort()
            self.account_starts[source] = [opened for opened, _ in accounts]

        periods = {row["period_id"] for row in self.reserved["accounting_period"]}
        for starts in (day for day in dates(self.start, self.end) if day.day == 1):
            ends = (starts + timedelta(days=32)).replace(day=1)
            period = str(starts)[:7]
            if period not in periods:
                closed = local_instant(ends + DAY, 16) if ends + DAY <= self.end else None
                self.add("accounting_period", period, str(starts), str(ends), closed)

    def _account(self, source, day, coordinate, namespace):
        count = bisect_right(self.account_starts[source], day)
        if count:
            choice = self.draws.index(namespace, coordinate, "account", count + max(1, count // 3))
            if choice < count:
                return source, self.accounts[source][choice][1]
        return None, None

    def _week(self, week):
        days = tuple(dates(max(week, self.start), min(week + WEEK - DAY, self.end)))
        seasonal = self.recipe["seasonal_multiplier"]
        day_weights = [seasonal["numerator"] if day.month in self.recipe["seasonal_months"] else seasonal["denominator"] for day in days]
        sales = defaultdict(list)
        demand = defaultdict(lambda: [0, None])
        week_key = str(week)
        for store in self.stores:
            weights = [weight if day >= store.opened else 0 for day, weight in zip(days, day_weights, strict=True)]
            count = self.draws.round(sum(weights) * self.profile["receipts_per_active_store_week"],
                                     7 * seasonal["denominator"], "store_week", (store.number, week_key))
            for slot in range(count):
                key = store.number, week_key, slot
                day = self.draws.weighted_day(days, weights, "store_sale", key)
                sale = self._plan_sale(store, day, key, slot)
                sales[day].append(sale)
                for sku, units, _, _ in sale.items:
                    self._add_demand(demand, store.number, sku, day, units)

        rates = [(date.fromisoformat(tier["starts_on"]), tier["orders"]) for tier in self.recipe["web_orders_per_100_store_receipts"]]
        web_weights = [len(sales[day]) * next(rate for start, rate in reversed(rates) if day >= start) for day in days]
        web = defaultdict(list)
        for slot in range(self.draws.round(sum(web_weights), 100, "web_week", (week_key,))):
            key = week_key, slot
            day = self.draws.weighted_day(days, web_weights, "web_order", key)
            order = self._plan_web(day, key, slot)
            web[day].append(order)
            for location, units in order.allocations:
                self._add_demand(demand, location, order.sku, day, units)

        replenishment = defaultdict(lambda: defaultdict(list))
        for (location, sku), (quantity, first) in demand.items():
            shortfall = quantity - self.stock.quantities[location, sku]
            if shortfall > 0:
                units = (shortfall + 11) // 12 * 12
                supplier = self.products[sku][1]
                replenishment[first][location, supplier].append((sku, units))
        for day in days:
            for (location, supplier), items in sorted(replenishment[day].items()):
                self._restock(day, location, supplier, sorted(items))
            for sale, sku, lot, net in self.returns.pop(day, []):
                self._write_return(day, sale, sku, lot, net)
            store_totals = defaultdict(lambda: [0, 0])
            for sale in sorted(sales[day], key=lambda item: (item.sold_at, item.key)):
                net, tax = self._write_sale(sale)
                totals = store_totals[sale.store.source]
                totals[0] += net
                totals[1] += tax
            web_total = sum(self._write_web(order) for order in web[day])
            for index in range(2):
                for order in web[day]:
                    if index < len(order.allocations):
                        self._ship_web(order, index)
            for source, (net, tax) in store_totals.items():
                self._sales_posting(day, source, net, tax)
            if web_total:
                self._sales_posting(day, "web_shop", web_total, 0)
            self._observations(day)

    @staticmethod
    def _add_demand(demand, location, sku, day, quantity):
        entry = demand[location, sku]
        entry[0] += quantity
        if entry[1] is None or day < entry[1]:
            entry[1] = day

    def _plan_sale(self, store, day, key, slot):
        items = []
        assortment = store.assortment
        first = self.draws.index("store_sale", key, "sku", len(assortment))
        items.append(assortment[first])
        if self.draws.index("store_sale", key, "basket_size", 5) == 0:
            offset = self.draws.index("store_sale", key, "second_sku", len(assortment) - 1)
            items.append(assortment[offset + (offset >= first)])
        basket = []
        for line, sku in enumerate(items, 1):
            gross = self.products[sku][0]
            units = 1 + (self.draws.index("store_line", (*key, line), "units", 8) == 0)
            discount = 500 if self.draws.index("store_line", (*key, line), "promotion", 5) == 0 else 0
            basket.append((sku, units, gross, discount))
        loyalty = "regional_loyalty" if store.source == "regional_pos" else "alder_loyalty"
        account = self._account(loyalty, day, key, "store_sale")
        sold_at = local_instant(day, 10 + slot % 4, slot % 60)
        return Sale(store, day, f"{key[1].replace('-', '')}-{slot:03}", sold_at, account, tuple(basket),
                    self.draws.index("store_sale", key, "tender", 4) == 0,
                    day + WEEK <= self.end and self.draws.index("store_sale", key, "return", 120) == 0)

    def _plan_web(self, day, key, slot):
        units = 1 + self.draws.index("web_order", key, "units", 4)
        if day >= MULTI_SITE and self.draws.index("web_order", key, "store_fulfillment", 3) == 0:
            selected = self.stores[self.draws.index("web_order", key, "location", len(self.stores))]
            assortment = selected.assortment
            allocations = ((selected.number, units),)
            if units > 1 and self.draws.index("web_order", key, "split", 3) == 0:
                allocations = ((CENTRE, 1), (selected.number, units - 1))
        else:
            assortment = self.skus
            allocations = ((CENTRE, units),)
        sku = assortment[self.draws.index("web_order", key, "sku", len(assortment))]
        number = f"WB-{key[0].replace('-', '')}-{slot:04}"
        return WebOrder(number, day, sku, self.products[sku][0], self._account("alder_loyalty", day, key, "web_order"), allocations)

    def _restock(self, day, location, supplier, items):
        stamp = f"{day:%y%m%d}-{location}-{supplier}"
        order, receipt = f"PO-{stamp}", f"GR-{stamp}"
        at = local_instant(day, 8)
        ordered_day = max(self.start, self.openings[location], day - DAY)
        self.add("purchase_order", order, supplier, location, str(ordered_day), "USD")
        self.add("goods_receipt", receipt, location, at)
        for line, (sku, quantity) in enumerate(items, 1):
            lot = f"LT-{stamp}-{line:04}"
            cost = self.products[sku][0] // 2
            self.add("purchase_order_line", order, line, sku, quantity, "closed", money(cost))
            self.add("stock_lot", lot, sku)
            self.add("goods_receipt_line", receipt, line, order, line, lot, quantity)
            self.add("stock_movement", f"MV-{lot}", location, lot, at, quantity, receipt, line, *NO_SALE_LINE, None, None)
            self.stock.receive(location, sku, lot, quantity)

    def _write_sale(self, sale):
        scope = sale.key
        location = sale.store.number
        self.add("store_sale_receipt", *scope, sale.sold_at, *sale.account, "USD")
        pre_cutover = sale.store.source == "alder_pos" and sale.day < CUTOVER
        prefix = "A" if sale.store.source == "alder_pos" else "R"
        net_total = 0
        for line, (sku, units, gross, discount) in enumerate(sale.items, 1):
            net = gross - discount
            net_total += units * net
            recorded = units * (gross if pre_cutover else net)
            self.add("store_sale_line", *scope, line, prefix + sku[3:], units, money(recorded), money(units * discount))
            if self.historical and pre_cutover and sale.day.year <= 2012:
                coordinate = location, str(sale.day), sale.number, line
                if self.draws.index("promotion_field", coordinate, "retained", 12) == 0:
                    blank = self.draws.index("promotion_field", coordinate, "blank", 3) == 0
                    code = "" if blank else "SAVE5" if discount else "NONE"
                    self.add("store_sale_line_promotion", *scope, line, code)
            for part, (lot, quantity) in enumerate(self.stock.take(location, sku, units), 1):
                movement = f"MV-{location}-{sale.number}-{line}-{part}"
                self.add("stock_movement", movement, location, lot, sale.sold_at, -quantity, None, None, *scope, line, None, None)
                if sale.returned and line == part == 1:
                    self.returns[sale.day + WEEK].append((sale, sku, lot, net))
        tax = sales_tax(net_total)
        total = net_total + tax
        self.add("store_receipt_tax", *scope, 1, money(tax))
        if sale.cash:
            cash = (total + 499) // 500 * 500
            self.add("store_receipt_tender", *scope, 1, "cash", sale.sold_at, money(cash), money(cash - total))
        else:
            self.add("store_receipt_tender", *scope, 1, "card", sale.sold_at, money(total), "0.00")
        return net_total, tax

    def _write_web(self, order):
        self.add("web_order", order.number, "web_shop", local_instant(order.day, 9), *order.account, "USD")
        quantity = sum(units for _, units in order.allocations)
        self.add("web_order_line", order.number, 1, order.sku, quantity, money(order.price * quantity))
        return order.price * quantity

    def _ship_web(self, order, index):
        location, units = order.allocations[index]
        shipment = f"SH-{order.number}-{index + 1}"
        at = local_instant(order.day, 15 + index)
        self.add("outbound_shipment", shipment, location, at)
        self.add("outbound_shipment_line", shipment, 1, order.number, 1, units)
        for part, (lot, moved) in enumerate(self.stock.take(location, order.sku, units), 1):
            self.add("stock_movement", f"MV-{shipment}-{part}", location, lot, at, -moved, None, None, *NO_SALE_LINE, None, None)

    def _write_return(self, day, sale, sku, lot, net):
        stamp = f"{sale.store.number}-{sale.number}"
        return_id, refund = f"RT-{stamp}", f"RF-{stamp}"
        at = local_instant(day, 9)
        tax = sales_tax(net)
        self.add("return_header", return_id, sale.store.source, sale.store.number, at)
        self.add("return_line", return_id, 1, 1, *sale.key, 1, None, None)
        self.add("refund", refund, return_id, at, money(net + tax), "USD")
        self.add("stock_movement", f"MV-{return_id}", sale.store.number, lot, at, 1, None, None, *NO_SALE_LINE, return_id, 1)
        self.stock.receive(sale.store.number, sku, lot, 1)
        entry = f"JE-{refund}"
        self._journal(entry, day, at, refund)
        self.add("ledger_line", entry, 1, "sales_returns", money(net), "0.00")
        self.add("ledger_line", entry, 2, "tax_payable", money(tax), "0.00")
        self.add("ledger_line", entry, 3, "tender_clearing", "0.00", money(net + tax))

    def _journal(self, entry, day, at, refund=None):
        self.add("ledger_entry", entry, str(day)[:7], str(day), at, "alder_finance", "USD", refund, *NO_SALE_LINE[:5])

    def _sales_posting(self, day, source, net, tax):
        entry = f"JE-{day}-{source}"
        self._journal(entry, day, local_instant(day, 18))
        account = "web_receivable" if source == "web_shop" else "tender_clearing"
        self.add("ledger_line", entry, 1, account, money(net + tax), "0.00")
        self.add("ledger_line", entry, 2, "merchandise_sales", "0.00", money(net))
        if tax:
            self.add("ledger_line", entry, 3, "tax_payable", "0.00", money(tax))

    def _observations(self, day):
        month_end = (day + DAY).month != day.month
        day_text = str(day)
        for store in self.stores:
            daily_report = day >= store.feed and received_nightly_feed(store.number, day)
            if store.opened > day or not (daily_report or month_end):
                continue
            for sku in store.panel:
                quantity = self.stock.quantities[store.number, sku]
                if daily_report:
                    self.add("store_inventory_daily", store.number, sku, day_text, quantity)
                if month_end:
                    self.add("store_inventory_monthly", store.number, sku, day_text, quantity)
