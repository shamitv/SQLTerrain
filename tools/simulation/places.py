"""Physical markets and order destinations. Localities are a fixed GeoNames extract."""

import csv
from functools import cache
from typing import NamedTuple

from ..reference_population import Draws
from .catalog import street_names
from .market import INPUTS


PEOPLE = INPUTS / "people"
NORTHEAST = frozenset("CT MA ME NH NJ NY PA RI VT".split())
WEST = frozenset("AK AZ CA CO HI ID MT NM NV OR UT WA WY".split())
REMOTE = {"AK", "HI"}


class Place(NamedTuple):
    city: str
    state: str
    postal_code: str

    @property
    def web_start(self):
        return 2011 if self.state in NORTHEAST else 2013 if self.state in WEST else 2012

    @property
    def transit_days(self):
        # Typical transit from the Northeast network, independent of actual carrier scans.
        if self.state in REMOTE:
            return 7
        if self.state in WEST:
            return 5
        if self.state in NORTHEAST:
            return 2
        return 3 if self.state in {"OH", "MI", "DE", "VA", "MD", "DC", "WV"} else 4


class Address(NamedTuple):
    street: str
    unit: str | None
    place: Place

    def fields(self):
        return self.street, self.unit, *self.place, "US"


def _localities():
    with (PEOPLE / "localities.csv").open(encoding="utf-8", newline="") as stream:
        entries = {}
        for row in csv.DictReader(stream):
            postal, city, state = row["postal_code"], row["city"], row["region_code"]
            if not city or not postal.isdigit() or len(postal) != 5 or postal in entries:
                raise ValueError(f"invalid postal locality {row}")
            entries[postal] = Place(city, state, postal)
        return entries


PLACES = _localities()
MARKETS = {year: tuple(p for p in PLACES.values() if p.web_start == year) for year in (2011, 2012, 2013)}
NETWORK = {year: tuple(p for p in PLACES.values() if p.web_start <= year) for year in MARKETS}

# A store keeps its identity across customer seeds. Reserve the three named sites.
ORIGINALS = {
    17: ("Linden Street", "10701"),
    24: ("River Road", "12203"),
    101: ("Riverside distribution center", "07114"),
}


@cache
def store_address(store_id: int) -> Address:
    draws = Draws(2002)
    places = MARKETS[2011]
    if store_id in ORIGINALS:
        name, postal = ORIGINALS[store_id]
        street = "Riverside Place" if store_id == 101 else name
        place = PLACES[postal]
    else:
        # Distribute each cohort over the network, including the smaller towns.
        cohort, offset = divmod(store_id, 1000)
        place = places[(cohort * 17 + offset * 37) % len(places)]
        street = street_names()[draws.index("location", (store_id,), "street", len(street_names()))]
    number = 10 + draws.index("location", (store_id,), "number", 979)
    return Address(f"{number} {street}", None, place)


def store_name(store_id: int) -> str:
    if store_id in ORIGINALS:
        return ORIGINALS[store_id][0]
    address = store_address(store_id)
    street = address.street.split(" ", 1)[1]
    return f"{address.place.city} – {street}"


def residence(draws, key, place: Place) -> Address:
    streets = street_names()
    street = streets[draws.index("residence", key, "street", len(streets))]
    number = 1 + draws.index("residence", key, "number", 1459)
    flat = draws.index("residence", key, "unit", 300)
    unit = f"Apt {flat // 8 + 1}{chr(65 + flat % 8)}" if flat < 96 else None
    return Address(f"{number} {street}", unit, place)
