"""Render the simulation catalog from the immutable release and additive source records."""

import argparse
import json

from ..expansion_schema import _group_tables, catalog_text
from ..warehouse_contract import validate_catalog
from ..warehouse_sql import load_order
from .market import ROOT

VERSION = '2.0.0'
ADDITIONS = (
    ("inventory", "2002-01-01", """
location_address|Physical address of a store or distribution center.|location_id|location_id:i street_line:t unit:t? city:t region_code:t postal_code:t country_code:t|location_id>location>location_id
store_calendar|Scheduled hours or a closure on a local store day.|store_id trading_date|store_id:i trading_date:d opens_at:z? closes_at:z? status_code:t|store_id>location>location_id
"""),
    ("customers", "2009-01-01", """
customer_household|Customer membership in a household from the recorded date.|customer_id effective_from|customer_id:i effective_from:d household_id:t|customer_id>customer>customer_id
customer_address_detail|Street, unit and postal code of a recorded customer address.|address_id|address_id:t street_line:t unit:t? postal_code:t|address_id>customer_address>address_id
"""),
    ("sales", "2011-01-01", """
web_delivery_address|Delivery destination recorded when the order was placed.|web_order_id|web_order_id:t street_line:t unit:t? city:t region_code:t postal_code:t country_code:t|web_order_id>web_order>web_order_id
"""),
    ("finance", "2011-01-01", """
web_payment_charge|Merchandise and tax charged through the web processor at fulfillment.|charge_id|charge_id:t web_order_id:t processor_id:t charged_at:z charged_amount:m|web_order_id>web_order>web_order_id;processor_id>payment_processor>processor_id
web_payment_settlement|Processor settlement confirmation for a web charge.|settlement_id|settlement_id:t charge_id:t settled_at:z settled_amount:m|charge_id>web_payment_charge>charge_id
"""),
    ("fulfillment", "2011-01-01", """
shipment_stock_issue|Lot issue associated with an outbound shipment line.|movement_id|movement_id:t shipment_id:t line_no:i|movement_id>stock_movement>movement_id;shipment_id line_no>outbound_shipment_line>shipment_id line_no
"""),
)


def catalog():
    previous = ROOT.parent / 'v1.2/analyst/catalog.json'
    result = json.loads(previous.read_text(encoding='utf-8'))
    result['catalog_version'] = VERSION
    for table in result['tables']:
        if table['name'] == 'product_catalog_listing':
            table['columns'].append({'name': 'description', 'type': 'text', 'nullable': False})
    for domain, start, data in ADDITIONS:
        result['tables'].extend(table for _, table in _group_tables(domain, '', start, data))
    load_order(validate_catalog(result))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    path = ROOT / 'analyst/catalog.json'
    content = catalog_text(catalog())
    if args.check:
        if path.read_text(encoding='utf-8') != content:
            parser.error('simulation catalog is stale')
    else:
        path.write_text(content, encoding='utf-8')
