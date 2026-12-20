"""Run all simulations and retain only the records needed for development calibration."""

import argparse
from contextlib import closing
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from ..generate_warehouse import read_json, retained_events, V1
from ..reference_bundle import RowSpool
from ..warehouse_contract import load_catalog, scratch_database
from ..warehouse_sql import sqlite_value, table_ddl
from .calibration import measure
from .config import resolve
from .engine import Simulation
from .market import ROOT

OBSERVED = """location store_register store_calendar store_sale_receipt store_sale_line store_receipt_tender
store_receipt_tax product_mapping product_lifecycle_event price_book_version price_book_item
price_book web_order_line web_order_reservation web_order_pickup outbound_shipment
outbound_shipment_line return_line ledger_entry ledger_line refund""".split()


class Projection:
    """Keep protected inputs, then project calibration columns into typed SQLite tables."""

    def __init__(self, fixtures, output, tables):
        self.database = fixtures.database
        self.records, self.keys = fixtures.records, fixtures.keys
        self.output = output
        self.inserts = {}
        for name in OBSERVED:
            table = tables[name]
            output.execute(table_ddl(table, 'sqlite'))
            fields = table["columns"]
            statement = f'INSERT INTO "{name}" VALUES (' + ','.join(['?']*len(fields)) + ')'
            scaled = [(i, col) for i, col in enumerate(fields) if col['type'] == 'decimal']
            self.inserts[name] = statement, scaled
            for row in fixtures.records(name):
                self.add(name, *(row[col['name']] for col in fields))

    def add(self, name, *values):
        definition = self.inserts.get(name)
        if definition is not None:
            statement, scaled = definition
            if scaled:
                values = list(values)
                for i, col in scaled:
                    values[i] = sqlite_value(col, values[i])
            self.output.execute(statement, values)


def trial(root, profile, seed, preset="standard", scale=100, progress=lambda _: None):
    tables = load_catalog(ROOT / "analyst/catalog.json")
    recipe = read_json(V1 / "maintainer/profiles.json")
    source = V1 / 'maintainer/fixtures/discovery'
    shared = read_json(source / 'common-rows.json')
    templates = read_json(source / 'shipment-updates.json')["v01"]
    settings = resolve(profile, preset, scale)
    with TemporaryDirectory(dir=root) as tmp, closing(scratch_database(Path(tmp)/"fixed")) as fixtures, \
            closing(scratch_database(Path(tmp)/"sample")) as db:
        spool = RowSpool(fixtures, tables)
        retained_events(spool, shared, templates, recipe["variants"]["v01"], recipe, seed, True)
        projection = Projection(spool, db, tables)
        Simulation(projection, settings, seed, shared).populate(progress)
        return {"trial": True, "profile": profile, "seed": seed, "simulation": settings,
                "calibration": measure(db, False)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--profile", default="small", choices=("small", "full"))
    parser.add_argument("--seed", type=int, default=2002)
    parser.add_argument("--preset", choices=("standard", "smoke"), default="standard")
    parser.add_argument("--scale", type=int, default=100)
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result = trial(args.output.parent, args.profile, args.seed, args.preset, args.scale,
                   lambda msg: print(msg, file=sys.stderr, flush=True))
    with args.output.open("x") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
        stream.write("\n")
