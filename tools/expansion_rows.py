"""Shared event and selection helpers for the expansion waves."""

from datetime import date, datetime, timedelta

from .reference_population import local_instant


RECEIPT_KEY = ("source_id", "store_id", "till_no", "trading_date", "receipt_no")
SALE_LINE_KEY = (*RECEIPT_KEY, "line_no")


def key(row, fields):
    return tuple(row[field] for field in fields)


def day_after(day, offset):
    return str(date.fromisoformat(day) + timedelta(days=offset))


def at(day, hour):
    return local_instant(date.fromisoformat(day), hour)


def later(instant, minutes):
    return (datetime.fromisoformat(instant) + timedelta(minutes=minutes)).isoformat(timespec="microseconds").replace("+00:00", "Z")


class ExpansionRows:
    def __init__(self, spool, profile):
        self.spool = spool
        self.count = {"small": 8, "full": 64}[profile]
        self.written = {}

    def once(self, table, *values):
        """Share an event or dimension selected by several dependent cases."""
        identity = table, tuple(values[i] for i in self.spool.keys[table])
        if identity in self.written:
            if self.written[identity] != values:
                raise ValueError(f"conflicting expansion rows for {identity}")
            return
        self.spool.add(table, *values)
        self.written[identity] = values

    def records(self, table, prefix=(), **options):
        return self.spool.records(table, prefix, **options)

    def one(self, table, *primary):
        rows = list(self.records(table, primary, limit=2))
        if len(rows) != 1:
            raise ValueError(f"expected one {table} row for {primary}, found {len(rows)}")
        return rows[0]

    def sale_cohorts(self):
        for year, source, location in ((2004, "alder_pos", 1000), (2012, "alder_pos", 1000),
                                       (2019, "regional_pos", 3000), (2023, "regional_pos", 3000)):
            for index, receipt in enumerate(self.records("store_sale_receipt", (source, location, "03"),
                                                         start=f"{year}-01-01", through=f"{year}-12-31", limit=self.count), 1):
                identity = key(receipt, RECEIPT_KEY)
                item = next(self.records("store_sale_line", identity, limit=1))
                movement = self.one("stock_movement", f'MV-{location}-{receipt["receipt_no"]}-{item["line_no"]}-1')
                sku = self.one("stock_lot", movement["lot_id"])["sku"]
                incoming = self.one("stock_movement", f'MV-{movement["lot_id"]}')
                receiving = self.one("goods_receipt_line", incoming["receiving_id"], incoming["receiving_line_no"])
                yield f"{year}-{location}-{index:03}", receipt, item, sku, receiving

    def web_cohorts(self):
        for year in (2012, 2019, 2023):
            for order in self.records("web_order", start=f"WB-{year}01", through=f"WB-{year}12~", limit=self.count):
                yield order
