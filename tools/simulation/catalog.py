"""Build dated merchandise and supply records for the simulated retailer."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date

from ..reference_population import DAY, local_instant, money
from .content import MATERIALS, PALETTES, TRADES, approved_content, families
from .market import END, START, price_cents

UNTIL = END + DAY
CITIES = ("Lowell", "Portland", "New Bedford", "Lancaster", "Albany", "Newark",
          "Providence", "Worcester", "Burlington", "Rochester", "Hartford", "York")
# Older articles entered on signed purchase orders (including loose units).
LEGACY = {
    "KTL-100": ("KETTLE", "Brushed", 41),
    "TRV-060": ("TRIVET", "Ink", 41),
    "APR-040": ("APRON", "Parchment", 52),
}


def street_names() -> tuple[str, ...]:
    return tuple(approved_content()["streets"])


def campaign_name(month: int) -> str:
    if not 1 <= month <= 12:
        raise ValueError("month must be in 1..12")
    return approved_content()["campaigns"][month - 1]


def supplier_terms(supplier: int) -> int:
    return (30, 45, 30, 60, 30, 15)[supplier % 6]


@dataclass(frozen=True)
class Product:
    sku: str
    supplier: int
    cents: int
    family: str
    start: date
    end: date
    cost: int
    department: str
    name: str
    pack: int
    weight_g: int
    switch: date
    successor: int

    @property
    def supply_end(self):
        return self.end - 30 * DAY if self.end < UNTIL else UNTIL

    @property
    def clearance_on(self):
        return self.supply_end

    def supplier_on(self, day):
        return self.supplier if day < self.switch else self.successor

    def cost_on(self, day, qty=0):
        if not self.start <= day < self.supply_end:
            raise ValueError(f"{self.sku} is not available for ordering on {day}")
        if self.sku in LEGACY:
            cents = 5000 if self.sku == "KTL-100" and day.year < 2021 else 2000
        else:
            basis = self.cost if day < self.switch else (self.cost * 96 + 50) // 100
            cents = price_cents(basis, day)
        return (cents * 95 + 50) // 100 if qty >= 50 * self.pack else cents


def _suppliers(add, draws, count, reserved, content):
    candidates = defaultdict(list)
    trades = tuple(TRADES)
    roots = content["suppliers"]
    for i in range(count):
        if i < len(reserved):
            supplier = reserved[i]["supplier_id"]
            trade = "textiles" if supplier == 52 else None
        else:
            j = i - len(reserved)
            supplier = 10000 + j
            trade = trades[j % len(trades)]
            # Rotate through distinct company stems before repeating one in another trade.
            stem = roots[(j // len(trades) + (j % len(trades)) * 11) % len(roots)]
            add("supplier", supplier, f"{stem} {TRADES[trade][0]}")
        candidates[trade].append(supplier)
        site, agreement = f"SITE-{supplier}", f"AGR-{supplier}"
        city = CITIES[draws.index("vendor", (supplier,), "site", len(CITIES))]
        add("supplier_site", site, supplier, city, "US")
        add("supplier_contact", f"SC-{supplier}", site, "Dispatch", f"orders@vendor{supplier}.example")
        add("supplier_qualification", f"SQ-{supplier}", site, str(START), "approved")
        add("supplier_agreement", agreement, site, str(START), "USD")
        add("supplier_agreement_term", agreement, "payment", supplier_terms(supplier))
    return candidates


def _quotes(add, product):
    previous = None
    for year in range(product.start.year, product.supply_end.year + 1):
        day = max(product.start, date(year, 1, 1))
        if day >= product.supply_end:
            break
        supplier = product.supplier_on(day)
        article = f"SI-{supplier}-{product.sku}"
        if supplier != previous:
            add("supplier_item", article, supplier, product.sku, f"{supplier}-{product.sku[3:]}")
            add("supplier_item_pack", article, "case", product.pack)
            if product.sku in LEGACY:
                add("supplier_item_pack", article, "each", 1)
            previous = supplier
        quote = f"Q-{year}-{article}"
        threshold = product.pack * 50
        add("supplier_item_quote", quote, article, str(day), money(product.cost_on(day)), "USD")
        add("supplier_item_approval", f"AP-{quote}", quote, str(day), "approved")
        add("supplier_cost_break", quote, threshold, money(product.cost_on(day, threshold)))


def _taxonomy(add, rules, content):
    add("product_unit", "EA", "each")
    for code, label in MATERIALS.items():
        add("product_material", code, label)
    for brand, name in content["brands"].items():
        add("product_brand", brand, name)
        add("brand_market", brand, "US", "United States")
    departments, categories = {}, {}
    for rule in rules:
        if rule.department not in departments:
            departments[rule.department] = dept = f"D{len(departments) + 1:02}"
            add("merchandise_department", dept, rule.department)
        key = (rule.department, rule.category)
        if key not in categories:
            categories[key] = category = f"C{len(categories) + 1:02}"
            add("merchandise_category", category, departments[rule.department], rule.category)
        add("merchandise_subcategory", rule.code, categories[key], rule.family.title())


def _details(add, product, rule, style, finish, collection, copy):
    sku, start = product.sku, str(product.start)
    add("product_variant", sku, style, finish)
    add("product_collection_item", collection, sku, start)
    add("product_market_listing", sku, "US", start)
    pack_id = "CASE-" + sku
    grams = product.weight_g * product.pack
    add("product_pack", pack_id, sku, product.pack, "EA")
    add("product_pack_dimension", pack_id, *rule.case_mm)
    add("product_pack_weight", pack_id, grams, grams + 120 + grams // 12)
    for i, (material, share) in enumerate(rule.materials, 1):
        add("product_material_component", sku, i, material, share)
    add("product_origin_declaration", sku, start, "US")
    add("product_safety_review", "SR-" + sku, sku, start, "approved")
    label = "Scent" if rule.finish_group == "scent" else "Finish"
    description = f"{copy} {label} {finish}. Size {rule.size}."
    add("product_catalog_listing", "CL-" + sku, sku, start, product.name, description)
    add("product_lifecycle_event", "L-" + sku, sku, start, "introduced")
    if product.end < UNTIL:
        add("product_lifecycle_event", "E-" + sku, sku, str(product.supply_end), "supply ended")
        add("product_lifecycle_event", "M-" + sku, sku, str(product.clearance_on), "clearance")
        add("product_lifecycle_event", "R-" + sku, sku, str(product.end), "retired")
    _quotes(add, product)


def _source_items(add, product):
    for source, prefix, epoch in (("alder_pos", "A", START), ("regional_pos", "R", date(2018, 1, 1))):
        day = max(epoch, product.start)
        if day >= product.end:
            continue
        code = prefix + product.sku[3:]
        until = str(product.end) if product.end < UNTIL else None
        add("source_item", source, code)
        add("source_item_import", source, code, local_instant(day, 0), product.sku)
        add("product_mapping", source, code, str(day), until, product.sku)


def _window(draws, style, n, earliest):
    # Keep a permanent range in every department, even at the smallest scale.
    phase = (n + n // 5) % 5 if n >= 5 else 0
    start, end = date(earliest, 1, 1), UNTIL
    if phase == 3:
        year = 2010 + draws.index("style", (style,), "retire", 16)
        end = date(year, 3 + draws.index("style", (style,), "last-month", 10), 1)
    elif phase == 4:
        year = max(earliest, 2003 + draws.index("style", (style,), "launch", 23))
        start = date(year, 1 + draws.index("style", (style,), "launch-month", 10), 1)
    return start, end


def build_catalog(spool, draws, sku_count, supplier_count, reserved):
    """Write article and supplier masters. Return only SKUs eligible for new activity."""
    add = spool.add
    content, rules = approved_content(), families()
    ordinary = sku_count - len(reserved["product"])
    new_suppliers = supplier_count - len(reserved["supplier"])
    if ordinary < 1 or new_suppliers < 0 or supplier_count == 0:
        raise ValueError("profile too small for reserved articles and suppliers")
    if new_suppliers > len(content["suppliers"]) * len(TRADES):
        raise ValueError("profile needs more approved supplier names")
    candidates = _suppliers(add, draws, supplier_count, reserved["supplier"], content)
    _taxonomy(add, rules, content)
    by_code = {rule.code: rule for rule in rules}
    if reserved["product"]:
        add("product_collection", "HOME", "House Essentials", str(START))
    for row in reserved["product"]:
        sku = row["sku"]
        code, finish, supplier = LEGACY[sku]
        rule = by_code[code]
        style = f"ST-{sku}"
        add("product_style", style, "ALDER", code, row["product_name"])
        product = Product(sku, supplier, rule.high_cents, rule.family, START, UNTIL,
                          2000, rule.department, row["product_name"], rule.case_units,
                          rule.unit_g, UNTIL, supplier)
        # Historical imports and mappings belong exclusively to their original sources.
        _details(add, product, rule, style, finish, "HOME", content["copy"][code])

    products, collections, alternatives = {}, {}, defaultdict(list)
    brands, names = tuple(content["brands"]), content["collections"]
    for n in range((ordinary + 1) // 2):
        cycle, index = divmod(n, len(rules))
        rule = rules[index]
        style = f"ST-{n + 1:05}"
        key = (style,)
        start, end = _window(draws, style, n, rule.first_year)
        collection_idx = (index * 19 + cycle) % len(names)
        collection = f"CO-{collection_idx + 1:03}"
        collections[collection] = (names[collection_idx], min(start, collections.get(collection, ("", UNTIL))[1]))
        brand = brands[(collection_idx + cycle // len(names)) % len(brands)]
        title = f"{names[collection_idx]} {rule.title}"
        add("product_style", style, brand, rule.code, title)
        palette = PALETTES[rule.finish_group]
        offset = 0 if n == 0 else draws.index("style", key, "finish", len(palette))
        steps = (rule.high_cents - rule.low_cents) // 50 + 1
        price = rule.low_cents + 50 * draws.index("style", key, "price", steps)
        cost = (price * (35 + draws.index("style", key, "wholesale", 21)) + 50) // 100
        pool = candidates[rule.trade] or candidates[None]
        if not pool:
            raise ValueError(f"missing supplier capability for {rule.trade}")
        slot = 0 if n == 0 else draws.index("style", key, "vendor", len(pool))
        supplier = successor = pool[slot]
        switch = UNTIL
        if len(pool) > 1 and (n == 0 or draws.index("style", key, "rebid", 4) == 0):
            year = 2013 + draws.index("style", key, "switch", 10)
            if start.year < year < end.year:
                switch, successor = date(year, 1, 1), pool[(slot + 1) % len(pool)]
        variants = []
        for i in range(min(2, ordinary - 2 * n)):
            number = n * 2 + i + 1
            # R70108 is a historical source code with unresolved early imports.
            sku = f"AH-{number + int(number >= 70108):05}"
            finish = palette[(offset + i) % len(palette)]
            name = f"{content['brands'][brand]} {title}, {finish}"
            product = Product(sku, supplier, price, rule.family, start, end, cost, rule.department,
                              name, rule.case_units, rule.unit_g, switch, successor)
            products[sku] = product
            add("product", sku, name, "each")
            _source_items(add, product)
            _details(add, product, rule, style, finish, collection, content["copy"][rule.code])
            variants.append(sku)
            if i == 0:
                alternatives[rule.code].append(product)
        if len(variants) == 2:
            add("product_substitute", *variants, str(start), "alternate finish")
    for collection, (name, day) in collections.items():
        add("product_collection", collection, name, str(day))
    for group in alternatives.values():
        for old in group:
            if old.end < UNTIL:
                available = (p for p in group if p.start <= old.clearance_on and p.end > old.end)
                replacement = max(available, key=lambda p: p.start, default=None)
                if replacement:
                    add("product_substitute", old.sku, replacement.sku, str(old.clearance_on), "line replacement")
    return products
