"""Local calendars, dated merchandise offers and seasonal traffic."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from random import Random

from ..reference_population import CENTRE, DAY, dates, local_instant, money
from .catalog import campaign_name
from .market import SALES, month_end, price_cents


def trading_hours(day):
    if (day.month, day.day) in ((1, 1), (12, 25)) or (
            day.month == 11 and day.weekday() == 3 and 22 <= day.day <= 28):
        return None
    if date(2020, 3, 21) <= day < date(2020, 4, 14):
        return None
    if day.weekday() == 6:
        return 11, 18
    return (9, 21) if day.month in (11, 12) else (10, 20)


@dataclass(frozen=True)
class Site:
    number: int
    opened: date
    source: str
    feed: date
    size: int


def sites(recipe, draws):
    result = []
    for i, (year, count) in enumerate(zip((2002, 2009, 2018, 2020), recipe["cohorts"], strict=True)):
        anchor = {2009: 17, 2018: 24}.get(year)
        numbers = [1000 * (i+1) + j for j in range(count - int(bool(anchor)))]
        if anchor:
            numbers.append(anchor)
        for number in numbers:
            # Acquired branches all enter the consolidated reporting perimeter together.
            opened = date(year, 1, 1)
            if year in (2009, 2020) and number != anchor:
                opened += DAY * draws.index("estate", (number,), "opening", 180)
            feed = date(2014, 1, 1) if number == 17 else max(date(2009, 1, 1), opened)
            size = 75 + draws.index("estate", (number,), "size", 51)
            result.append(Site(number, opened, "regional_pos" if year == 2018 else "alder_pos", feed, size))
    return result


def traffic(draws, site, first, baseline):
    """Allocate a monthly demand forecast before any of the visits take place."""
    key = site.number, str(first)
    rng = Random(draws.value("traffic", key, "day"))
    weights = {}
    for day in dates(first, month_end(first)):
        if day < site.opened or not trading_hours(day):
            continue
        weight = (87, 81, 89, 95, 116, 156, 116)[day.weekday()]
        if day.month == 11 and day.weekday() == 4 and 23 <= day.day <= 29:
            weight *= 3
        if day.month == 12 and 19 <= day.day <= 24:
            weight *= 1.6
        weights[day] = round(weight * rng.gammavariate(18, 1))
    if not weights:
        return {}
    # Vary store performance around the market with stable size and local variation.
    market = SALES[first.year, first.month] * 12 / sum(SALES[2002, m] for m in range(1, 13))
    target = baseline * market * site.size / 100
    if site.opened > first:
        target *= (month_end(first) - site.opened).days / month_end(first).day
    target *= 0.97 + 0.06 * rng.random()
    total = sum(weights.values())
    return {day: round(target * weight / total) for day, weight in weights.items()}


class Range:
    """A site's assortment, price books and campaigns are inputs to sales."""

    def __init__(self, add, site, products, draws, count, pilot):
        self.add, self.site, self.draws = add, site, draws
        self.pilot = pilot
        n = site.number
        self.book = f"PB-{n}"
        self.area = f"AREA-{n}"
        add("price_book", self.book, n, "USD", "Regular retail")
        add("sale_service_area", self.area, n, "Shop floor" if n != CENTRE else "Web shop")
        if n != CENTRE:
            add("store_register", f"REG-{n}", n, site.source, "03")
        self.order = sorted(products.values(), key=lambda p: (
            p.sku != "AH-00001", draws.value("range", (n, p.sku), "priority")))
        self.count = count
        self.listed = set()
        self.active = {}
        self.prices = {}
        self.offers = {}
        self.popularity = {}

    def update(self, day, supply, daily_units):
        n = self.site.number
        if not self.prices or (day.month == day.day == 1):
            self.version = f"{self.book}-{day.year}"
            end = date(day.year+1, 1, 1)
            self.add("price_book_version", self.version, self.book, str(day), str(end))
            self.prices.clear()
            for p in self.order:
                if p.start < end and p.end > day:
                    price = price_cents(p.cents, day)
                    if self.pilot and p.sku == "AH-00001":
                        price = 1000
                    self.prices[p.sku] = price
                    self.add("price_book_item", self.version, p.sku, money(price))
        # Retain the active range until retirement. Vacancies admit new launches.
        self.active = {s: p for s, p in self.active.items() if day < p.end}
        for p in self.order:
            if len(self.active) >= self.count:
                break
            if p.sku in self.active or not p.start <= day < p.supply_end:
                continue
            self.active[p.sku] = p
            if p.sku not in self.listed:
                supply.list_item(n, p, day, daily_units / self.count)
                self.listed.add(p.sku)
                self.popularity[p.sku] = 1 + self.draws.index("demand", (n, p.sku), "weight", 12)**2
        self.day = day
        self.offers.clear()
        self.related = defaultdict(list)
        self.weights = []
        for sku, p in self.active.items():
            self.related[p.department].append(sku)
            seasonal = day.month in (11, 12) and p.department in ("Dining", "Home Decor")
            deal = self.draws.index("offer", (n, str(day), sku), "rate", 12)
            last_month = p.end <= month_end(day) + DAY and p.end.year <= 2025
            bps = 35 if last_month else (10 + deal * 5 if deal < (4 if seasonal else 2) else 0)
            if bps and not (self.pilot and sku == "AH-00001"):
                self.offers[sku] = self.prices[sku] * bps // 100
            self.weights.append(self.popularity[sku] * (2 if seasonal else 1) * (1.4 if bps else 1))
        self.keys = list(self.active)
        if self.offers:
            campaign = f"CM-{n}-{day}"
            self.add("sales_campaign", campaign, n, str(day), str(month_end(day) + DAY), campaign_name(day.month))
            self.add("sales_campaign_approval", "AP-"+campaign, campaign, str(day), "Merchandising")
            self.add("sales_campaign_placement", "PL-"+campaign, campaign, self.area, str(day))
            for sku, discount in self.offers.items():
                self.add("sales_campaign_item", campaign, sku, money(discount))

    def basket(self, rng, supply, *, web=False):
        n = self.site.number
        if not self.keys:
            return []
        preferred = rng.choices(self.keys, weights=self.weights)[0]
        related = self.related[self.active[preferred].department]
        choices = [preferred, *rng.choices(related, k=2), *rng.choices(self.keys, k=4)]
        lines = []
        desired = 1 if web else rng.choices([1, 2, 3, 4], weights=[58, 29, 10, 3])[0]
        for sku in dict.fromkeys(choices):
            available = supply.free(n, sku)
            # In the short pilot the branch sets aside two for counter pickup.
            if self.pilot and n == 1000 and sku == "AH-00001" and self.day.month == 5:
                available -= 2
            if available <= 0:
                continue
            price = self.prices[sku]
            discount = self.offers.get(sku, 0)
            # Higher-priced goods are bought in smaller quantities.
            qty = 1 + int(rng.random() < (.3 if price < 2000 else .08))
            lines.append((sku, min(qty, available), price, discount))
            if len(lines) >= desired:
                break
        return lines

    def session(self, day):
        n = self.site.number
        hours = trading_hours(day)
        if not hours:
            self.add("store_calendar", n, str(day), None, None, "closed")
            return None
        start, end = (local_instant(day, hour) for hour in hours)
        session = f"DAY-{n}-{day}"
        self.add("store_calendar", n, str(day), start, end, "open")
        self.add("register_session", session, f"REG-{n}", str(day), start)
        self.add("register_session_close", session, end, "closed")
        return session
