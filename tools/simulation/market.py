"""Frozen, unadjusted market indicators. Money in the simulation is integer cents."""

from calendar import monthrange
import csv
from datetime import date
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "contract" / "v2"
INPUTS = ROOT / "maintainer"
START, END = date(2002, 1, 1), date(2025, 12, 31)
SALES, PRICES, ONLINE = {}, {}, {}
with (INPUTS / "market.csv").open(encoding="ascii", newline="") as stream:
    rows = csv.reader(stream)
    next(rows)
    for month, sales, price, web in rows:
        key = tuple(map(int, month.split("-")))
        SALES[key] = int(sales)
        if price:
            PRICES[key] = int(Decimal(price) * 1000)
        if web:
            ONLINE[key] = int(Decimal(web) * 100)  # basis points


def price_cents(base_cents: int, day: date) -> int:
    """One annual price list, using the December index for each basket year."""
    base = PRICES[2002, 12]
    index = PRICES[day.year, 12]
    return max(1, (base_cents * index + base // 2) // base)


def online_share(day):
    if day.year < 2011:
        return 0
    month = (day.month - 1) // 3 * 3 + 1
    rate = ONLINE[day.year, month]
    return rate if day.year > 2011 else rate * (month + 2) // 12


def month_end(day):
    return day.replace(day=monthrange(day.year, day.month)[1])
