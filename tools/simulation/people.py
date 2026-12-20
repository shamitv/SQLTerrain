"""Customer identity, effective addresses, loyalty and order-time destinations."""

from bisect import bisect_right
from collections import defaultdict
import csv
from dataclasses import dataclass
from datetime import date, datetime
from functools import cache
from itertools import accumulate
from unicodedata import normalize

from ..expansion_rows import later
from ..reference_population import DAY, ZONE, local_instant
from .market import END
from .places import Address, MARKETS, NETWORK, PEOPLE, residence, store_address, store_name

ALDER, REGIONAL = "alder_loyalty", "regional_loyalty"
PROGRAMS = {
    ALDER: ("ALDER-REWARDS", "Alder Rewards", date(2009, 1, 1), "Silver", "Gold"),
    REGIONAL: ("REG-REWARDS", "Regional Rewards", date(2013, 1, 1), "Standard", "Preferred"),
}
UPGRADE = 500
COST = 40
WEB_START = local_instant(date(2011, 1, 1), 0)
CUTOFF = local_instant(END + DAY, 0)


@cache
def _distribution(kind, exclude=frozenset()):
    with (PEOPLE / f"{kind}.csv").open(encoding="utf-8", newline="") as stream:
        rows = csv.reader(stream)
        next(rows)
        names, weights = zip(*(row for row in rows if row[0] not in exclude))
    return names, tuple(accumulate(map(int, weights)))


def _name(draws, key, kind, distribution=None):
    names, totals = distribution or _distribution(kind)
    position = draws.index("names", key, kind, totals[-1])
    return names[bisect_right(totals, position)]


@cache
def _cohorts():
    """Use national five-year frequencies, with Census names for the remaining mass."""
    folder = PEOPLE / "standard"
    with (folder / "spellings.csv").open(encoding="utf-8", newline="") as stream:
        spellings = {row["base"]: row["spelling"] for row in csv.DictReader(stream)}
    groups = defaultdict(list)
    with (folder / "given_history.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            groups[int(row["born_from"])].append((row["given_name"], int(row["count"])))
    cohorts = {}
    for year, entries in groups.items():
        names, counts = zip(*entries)
        common = names, tuple(accumulate(counts))
        other = _distribution("given", frozenset(names))
        cohorts[year] = common, other
    return cohorts, spellings


def _enrollment_name(draws, key, opened):
    # The youngest possible year in a selected five-year block is at least
    # 18 calendar years before enrollment. No date of birth enters the warehouse.
    year = opened.year - 22 - draws.index("names", key, "cohort", 48)
    cohorts, spellings = _cohorts()
    common, other = cohorts[year // 5 * 5]
    base = _name(draws, key, "history", common) or _name(draws, key, "given", other)
    if base in spellings and draws.index("names", key, "spelling", 4) == 0:
        return spellings[base]
    return base


@dataclass(slots=True)
class Member:
    opened: date
    home: Address
    moved: date | None = None
    new_home: Address | None = None
    earned: int = 0
    upgraded: date | None = None

    def address(self, day):
        if self.moved and day >= self.moved:
            return self.new_home
        return self.home


class Directory:
    def __init__(self, spool, draws):
        self.add = spool.add
        self.draws = draws
        self.members = {}
        self.pools = defaultdict(list)
        self.visit_day = None
        self.visits = {}
        self.summary_day = None
        self.summary = defaultdict(lambda: [0, 0])

    def _index(self, source, number, member):
        # A small group of regulars visits more often than occasional customers.
        frequency = self.draws.index("member", (source, number), "frequency", 100)
        weight = 6 if frequency < 5 else 2 if frequency < 25 else 1
        for start, end, home in ((member.opened, member.moved, member.home),
                                 (member.moved, None, member.new_home)):
            if home is None:
                continue
            place = home.place
            entries = [(start, number, end)] * weight
            for market in (place.postal_code, place.state, place.web_start):
                self.pools[source, market].extend(entries)
        self.members[source, number] = member

    def account(self, source: str, day: date, key: tuple, store_id: int | None):
        """Prefer local customers for store visits and collections, guests remain anonymous."""
        channel = "store" if source in ("alder_pos", "regional_pos") else "web"
        source = {"alder_pos": ALDER, "regional_pos": REGIONAL, "web_shop": ALDER}.get(source, source)
        if day < PROGRAMS[source][2]:
            return None, None
        if self.visit_day != day:
            self.visits.clear()
            self.visit_day = day
        draw = self.draws.index
        if draw("visit", key, "guest", 100) < (32 if store_id is None else 40):
            return None, None
        if store_id is not None:
            site = store_address(store_id).place
            scope = draw("visit", key, "travel", 100)
            markets = [site.postal_code, site.state, 2011]
            if scope >= 78:
                markets = [site.state, 2011] if scope < 95 else [2011]
        else:
            places = NETWORK[min(2013, day.year)]
            market = places[draw("visit", key, "market", len(places))].web_start
            markets = [market] if market == 2011 else [market, 2011]
        for market in markets:
            candidates = self.pools.get((source, market), ())
            eligible = bisect_right(candidates, (day, "\uffff"))
            if not eligible:
                continue
            for attempt in range(3):
                index = draw("visit", key, f"account-{market}-{attempt}", eligible)
                _, number, moved = candidates[index]
                # Limit early days with few members to one checkout per channel per person.
                # Unmatched shoppers can still buy anonymously.
                visit = channel, source, number
                if (moved is None or day < moved) and self.visits.get(visit, key) == key:
                    self.visits[visit] = key
                    return source, number
        return None, None

    def checkout(self, order_id: str, placed_at: str, source: str | None, account_no: str | None,
                 pickup_store: int | None) -> int:
        """Capture the destination at placement. The early feed retained only the region."""
        day = datetime.fromisoformat(placed_at).astimezone(ZONE).date()
        if placed_at < WEB_START or placed_at >= CUTOFF or (pickup_store is not None and day.year < 2020):
            raise ValueError(f"order outside channel availability: {order_id}")
        key = (order_id,)
        checkout = f"CO-{order_id}"
        member = self.members[source, account_no] if source is not None else None
        if member and member.opened > day:
            raise ValueError(f"account not yet opened for {order_id}")
        if pickup_store is not None:
            destination = store_address(pickup_store)
        elif member and self.draws.index("checkout", key, "gift", 100) >= 11:
            destination = member.address(day)
        else:
            choices = NETWORK[min(day.year, 2013)]
            place = choices[self.draws.index("checkout", key, "destination", len(choices))]
            destination = residence(self.draws, key, place)
        duration = 3 + self.draws.index("checkout", key, "duration", 17)
        mobile = self.draws.index("checkout", key, "device", 100) < min(65, 4 + 5 * (day.year - 2011))
        self.add("web_checkout", checkout, order_id, max(WEB_START, later(placed_at, -duration)),
                 "mobile browser" if mobile else "web browser")
        self.add("web_checkout_contact", checkout, "US", destination.place.state)
        if pickup_store is None and day.year >= 2013:
            self.add("web_delivery_address", order_id, *destination.fields())
        option = "collect" if pickup_store is not None else "standard parcel"
        self.add("web_checkout_delivery_option", checkout, 1, option, max(WEB_START, later(placed_at, -1)))
        self.add("web_order_status_event", f"OS-{order_id}-1", order_id, "accepted", placed_at)
        confirmation = later(placed_at, 1 + self.draws.index("checkout", key, "confirmation", 3))
        if confirmation < CUTOFF:
            self.add("web_order_confirmation", f"OC-{order_id}", order_id, confirmation, "email")
        return destination.place.transit_days

    def _statements(self):
        for (source, number), (earned, redeemed) in self.summary.items():
            program = PROGRAMS[source][0]
            self.add("loyalty_points_statement", f"LS-{program}-{number}-{self.summary_day}",
                     program, source, number, str(self.summary_day), earned, redeemed)
        self.summary.clear()

    def award(self, receipt_key: tuple, sold_at: str, account: tuple, net_cents: int):
        """Award whole merchandise dollars. Thresholds take effect the next trading day."""
        source, number = account
        if source is None or net_cents < 100:
            return
        day = date.fromisoformat(receipt_key[3])
        if day != self.summary_day:
            if self.summary_day and day < self.summary_day:
                raise ValueError("loyalty receipts must be in local trading day order")
            self._statements()
            self.summary_day = day
        program, _, _, basic, elite = PROGRAMS[source]
        member = self.members[account]
        tier = elite if member.upgraded and member.upgraded <= day else basic
        sale = "-".join(map(str, receipt_key))
        award = f"AW-{sale}"
        points = net_cents // 100
        self.add("loyalty_points_award", award, program, source, number, *receipt_key, points)
        self.add("loyalty_tier_assessment", f"TA-{sale}", program, source, number, sold_at, tier)
        self.summary[account][0] += points
        member.earned += points
        if member.upgraded is None and member.earned >= UPGRADE and day < END:
            member.upgraded = day + DAY
        # A reward may use a single award. It never depends on the order of same-day receipts.
        if points >= COST and self.draws.index("loyalty", receipt_key, "redeem", 8) == 0:
            redemption = f"RD-{sale}"
            self.add("loyalty_reward_redemption", redemption, f"RW-{program}", award, later(sold_at, 1), COST)
            self.add("loyalty_reward_delivery", f"LV-{sale}", redemption, later(sold_at, 2), "store counter")
            self.summary[account][1] += COST

    def finish(self):
        """Publish whole effective intervals only after the last award is known."""
        self._statements()
        for (source, number), member in self.members.items():
            _, _, _, basic, elite = PROGRAMS[source]
            start = local_instant(member.opened, 0)
            boundary = local_instant(member.upgraded, 0) if member.upgraded else None
            self.add("customer_tier_history", source, number, start, boundary, basic)
            if boundary:
                self.add("customer_tier_history", source, number, boundary, None, elite)


def _profile(directory, customer, household, source, number, member, given, family):
    add, draws = directory.add, directory.draws
    day = member.opened
    opened = str(day)
    key = (customer,)
    add("customer_profile", customer, "es" if draws.index("profile", key, "language", 12) == 0 else "en", opened)
    add("customer_household", customer, opened, f"HH-{household}")
    add("customer_name", f"NM-{customer}", customer, opened, given, family)
    if (END - day).days > 365 and draws.index("profile", key, "renamed", 10) == 0:
        change = day + DAY * (365 + draws.index("profile", key, "rename", (END - day).days - 364))
        replacement = _name(draws, (customer, "change"), "family")
        if replacement != family:
            add("customer_name", f"NM-{customer}-2", customer, str(change), given, replacement)
    for version, (since, address) in enumerate(((day, member.home), (member.moved, member.new_home)), 1):
        if address is None:
            continue
        address_id = f"AD-{customer}-{version}"
        add("customer_address", address_id, customer, address.place.city, address.place.state, "US")
        add("customer_address_detail", address_id, address.street, address.unit, address.place.postal_code)
        add("customer_address_usage", address_id, "delivery", str(since))
    contact = f"CT-{customer}"
    handle = normalize("NFD", given).encode("ascii", "ignore").decode().lower()
    mailbox = f"{handle}.{customer}@members.example"
    add("customer_contact", contact, customer, "email", mailbox)
    add("customer_contact_preference", customer, "EMAIL", "email")
    hour = 8 + draws.index("profile", key, "hour", 11)
    consent = draws.index("profile", key, "consent", 10) < 7
    instant = local_instant(day, hour)
    add("customer_identity_review", f"IR-{source}-{number}", customer, source, number, instant, "matched")
    add("customer_consent_event", f"CE-{customer}", customer, "EMAIL", instant, consent)
    if not consent:
        add("contact_suppression", f"CS-{customer}", customer, "EMAIL", instant, "Declined offers")
    minutes = 1 + draws.index("profile", key, "verify", 45)
    add("customer_contact_verification", f"CV-{customer}", contact, later(instant, minutes), "email confirmation")
    add("loyalty_membership", PROGRAMS[source][0], source, number, opened)


def _household(draws, household, stores):
    key = (household,)
    source = REGIONAL if draws.index("household", key, "issuer", 5) == 0 else ALDER
    first = PROGRAMS[source][2]
    sites = stores[source]
    if source == ALDER and draws.index("household", key, "online", 10) < 3:
        places = MARKETS[2012] + MARKETS[2013]
        place = places[draws.index("household", key, "place", len(places))]
        first = date(place.web_start, 1, 1)
    else:
        place = sites[draws.index("household", key, "site", len(sites))]
    opened = first + DAY * draws.index("household", key, "open", (END - first).days + 1)
    member = Member(opened, residence(draws, key, place))
    if (END - opened).days > 365 and draws.index("household", key, "move", 10) < 3:
        member.moved = opened + DAY * (365 + draws.index("household", key, "move_day", (END - opened).days - 364))
        if draws.index("household", key, "long_move", 3) == 0:
            options = NETWORK[min(2013, max(2011, member.moved.year))] if source == ALDER else sites
            place = options[draws.index("household", key, "away", len(options))]
        member.new_home = residence(draws, (*key, "moved"), place)
    return source, member


def build_people(spool, draws, customer_count: int, reserved: dict, stores: list, *, standard=False) -> Directory:
    """Build all profiles once. Account 4817 stays outside ordinary selection."""
    directory = Directory(spool, draws)
    add = directory.add
    sites = {ALDER: [], REGIONAL: []}
    locations = {101}
    for store_id, _, pos in sorted(stores):
        locations.add(store_id)
        sites[REGIONAL if pos == "regional_pos" else ALDER].append(store_address(store_id).place)
    for store_id in sorted(locations):
        add("location_address", store_id, *store_address(store_id).fields())
    for source, (program, title, start, basic, elite) in PROGRAMS.items():
        if not sites[source]:
            sites[source] = MARKETS[2011]
        add("loyalty_program", program, source, title)
        for tier, points in ((basic, 0), (elite, UPGRADE)):
            add("loyalty_tier_rule", program, tier, str(start), points)
        add("loyalty_reward", f"RW-{program}", program, "Canvas market bag", COST)
    add("contact_permission_type", "EMAIL", "Email offers")

    accounts = {(row["source_id"], row["customer_no"]): row for row in reserved["customer_account"]}
    for mapping in reserved["customer_account_mapping"]:
        source, number, customer = mapping["source_id"], mapping["customer_no"], mapping["customer_id"]
        day = date.fromisoformat(accounts[source, number]["opened_on"])
        place = store_address(17 if source == ALDER else 24).place
        member = Member(day, residence(draws, (customer,), place))
        _profile(directory, customer, customer, source, number, member, _name(draws, (customer,), "given"),
                 _name(draws, (customer,), "family"))
    ordinary = customer_count - len(reserved["customer"])
    if ordinary < 0:
        raise ValueError("customer count cannot omit reserved profiles")
    for i in range(ordinary):
        customer = 100000 + i
        number = str(customer)
        # A second member may enroll later, but never acquires a separate household's history.
        shared = i % 2 and draws.index("member", (customer,), "shared", 3) == 0
        household = customer - int(shared)
        source, member = _household(draws, household, sites)
        if shared:
            wait = draws.index("member", (customer,), "wait", min((END - member.opened).days + 1, 731))
            member.opened += DAY * wait
            if member.moved and member.opened >= member.moved:
                member.home, member.moved, member.new_home = member.new_home, None, None
        family_key = household if draws.index("member", (customer,), "surname", 4) else customer
        family = _name(draws, (family_key,), "family")
        add("customer", customer)
        add("customer_account", source, number, str(member.opened))
        add("customer_account_mapping", source, number, local_instant(member.opened, 0), None, customer)
        given = (_enrollment_name(draws, (customer,), member.opened) if standard
                 else _name(draws, (customer,), "given"))
        _profile(directory, customer, household, source, number, member, given, family)
        directory._index(source, number, member)
    for pool in directory.pools.values():
        pool.sort()
    return directory
