"""Validate customer and destination evidence from the loaded business tables."""

from datetime import datetime
from zoneinfo import ZoneInfo

from .places import NORTHEAST, PLACES


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _numbers(connection, query):
    return [int(value or 0) for value in connection.execute(query).fetchone()]


def _localities(connection):
    rows = connection.execute("""
        SELECT 'site', city, region_code, postal_code, country_code FROM location_address
        UNION
        SELECT 'home', a.city, a.region_code, d.postal_code, a.country_code
        FROM customer_address a JOIN customer_address_detail d USING (address_id)
        UNION
        SELECT 'parcel', city, region_code, postal_code, country_code FROM web_delivery_address
    """)
    states = set()
    for kind, city, state, postal, country in rows:
        _require(country == "US" and PLACES.get(postal) == (city, state, postal),
                 f"unknown {kind} locality {city} {state} {postal}")
        if kind == "site":
            _require(state in NORTHEAST, f"site outside the Northeast at {postal}")
        elif kind == "parcel":
            states.add(state)
    return sorted(states)


def _profiles(connection):
    customers, profiles, moves, changes, invalid = _numbers(connection, """
        WITH names AS (
            SELECT customer_id, MIN(recorded_on) AS first_on, COUNT(*) AS n,
                   COUNT(DISTINCT recorded_on) AS dates
            FROM customer_name GROUP BY customer_id
        ), homes AS (
            SELECT customer_id, MIN(u.effective_from) AS first_on, COUNT(*) AS n,
                   COUNT(DISTINCT u.effective_from) AS dates, COUNT(d.address_id) AS details
            FROM customer_address a
            LEFT JOIN customer_address_usage u ON u.address_id = a.address_id AND u.usage_code = 'delivery'
            LEFT JOIN customer_address_detail d ON d.address_id = a.address_id
            GROUP BY customer_id
        ), households AS (
            SELECT customer_id, MIN(effective_from) AS first_on
            FROM customer_household GROUP BY customer_id
        )
        SELECT COUNT(*), COUNT(p.customer_id), SUM(h.n - 1), SUM(n.n - 1),
               SUM(CASE WHEN n.first_on = p.created_on AND h.first_on = p.created_on
                         AND f.first_on = p.created_on AND h.details = h.n
                         AND h.dates = h.n AND n.dates = n.n THEN 0 ELSE 1 END)
        FROM customer c LEFT JOIN customer_profile p USING (customer_id)
        LEFT JOIN names n USING (customer_id) LEFT JOIN homes h USING (customer_id)
        LEFT JOIN households f USING (customer_id)
    """)
    _require(customers == profiles and invalid == 0, "missing or ambiguous customer history")
    shared, conflicts = _numbers(connection, """
        WITH homes AS (
            SELECT a.customer_id, a.region_code, a.city, d.postal_code, d.street_line, d.unit,
                   ROW_NUMBER() OVER (PARTITION BY a.customer_id ORDER BY u.effective_from DESC) AS pos
            FROM customer_address a JOIN customer_address_usage u USING (address_id)
            JOIN customer_address_detail d USING (address_id)
            WHERE u.usage_code = 'delivery'
        ), memberships AS (
            SELECT household_id, customer_id,
                   ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY effective_from DESC) AS pos
            FROM customer_household
        ), residences AS (
            SELECT household_id, region_code, city, postal_code, street_line, unit, COUNT(*) AS n
            FROM homes h JOIN memberships m USING (customer_id) WHERE h.pos = 1 AND m.pos = 1
            GROUP BY household_id, region_code, city, postal_code, street_line, unit
        )
        SELECT SUM(CASE WHEN n > 1 THEN 1 ELSE 0 END), COUNT(*) - COUNT(DISTINCT household_id)
        FROM residences
    """)
    _require(conflicts == 0, "members of a shared household have different current addresses")
    return {"customers": customers, "address_changes": moves, "name_changes": changes,
            "shared_households": shared}


def _visits(connection):
    sites, located, total, identified = _numbers(connection, """
        SELECT (SELECT COUNT(*) FROM location), (SELECT COUNT(*) FROM location_address),
               COUNT(*), COUNT(customer_no) FROM store_sale_receipt
    """)
    _require(sites == located, "missing location address")
    visits, repeat, local, nearby, invalid = _numbers(connection, """
        WITH homes AS (
            SELECT a.customer_id, a.region_code, d.postal_code, u.effective_from,
                   LEAD(u.effective_from) OVER (
                       PARTITION BY a.customer_id ORDER BY u.effective_from) AS next_on
            FROM customer_address a JOIN customer_address_usage u USING (address_id)
            JOIN customer_address_detail d USING (address_id) WHERE u.usage_code = 'delivery'
        ), traffic AS (
            SELECT m.customer_id, COUNT(*) AS visits,
                   SUM(CASE WHEN s.postal_code = h.postal_code THEN 1 ELSE 0 END) AS local_zip,
                   SUM(CASE WHEN s.region_code = h.region_code THEN 1 ELSE 0 END) AS same_state,
                   SUM(CASE WHEN h.customer_id IS NULL OR t.tier_name IS NULL THEN 1 ELSE 0 END) AS missing
            FROM store_sale_receipt r
            JOIN location_address s ON s.location_id = r.store_id
            LEFT JOIN customer_account_mapping m ON m.source_id = r.customer_source_id
                AND m.customer_no = r.customer_no AND m.valid_from <= r.sold_at
                AND (m.valid_to IS NULL OR r.sold_at < m.valid_to)
            LEFT JOIN customer_tier_history t ON t.source_id = r.customer_source_id
                AND t.customer_no = r.customer_no AND t.valid_from <= r.sold_at
                AND (t.valid_to IS NULL OR r.sold_at < t.valid_to)
            LEFT JOIN homes h ON m.customer_id = h.customer_id AND h.effective_from <= r.trading_date
                AND (h.next_on IS NULL OR r.trading_date < h.next_on)
            WHERE r.customer_no IS NOT NULL
            GROUP BY m.customer_id
        )
        SELECT SUM(visits), SUM(CASE WHEN visits > 1 THEN 1 ELSE 0 END),
               SUM(local_zip), SUM(same_state), SUM(missing) FROM traffic
    """)
    _require(visits == identified and invalid == 0, "effective customer joins lose or duplicate visits")
    return {"locations": sites, "identified_store_receipts": identified, "anonymous_store_receipts": total - identified,
            "repeat_store_customers": repeat, "same_zip_receipts": local, "same_state_receipts": nearby}


def _destinations(connection):
    # At each January boundary the Eastern trading day starts at 05:00 UTC.
    # Drive both checks from checkout rows to probe the order primary keys in SQLite.
    orders, observed, distinct_orders, guest, pickup, detailed, old, invalid = _numbers(connection, """
        WITH collections AS (
            SELECT DISTINCT web_order_id, location_id FROM web_order_reservation
        )
        SELECT (SELECT COUNT(*) FROM web_order), COUNT(*), COUNT(DISTINCT c.web_order_id),
            SUM(CASE WHEN o.customer_no IS NULL THEN 1 ELSE 0 END), COUNT(r.location_id),
            COUNT(d.web_order_id),
            SUM(CASE WHEN o.placed_at < '2013-01-01T05:00:00.000000Z' THEN 1 ELSE 0 END),
            SUM(CASE
                WHEN o.web_order_id IS NULL OR c.opened_at > o.placed_at OR a.contact_country <> 'US'
                  OR a.checkout_id IS NULL OR p.checkout_id IS NULL OR p.selected_at > o.placed_at
                  OR p.selected_at < c.opened_at OR o.placed_at < '2011-01-01T05:00:00.000000Z' THEN 1
                WHEN o.customer_no IS NOT NULL AND m.customer_id IS NULL THEN 1
                WHEN r.location_id IS NOT NULL THEN CASE
                  WHEN p.option_code = 'collect' AND d.web_order_id IS NULL
                    AND a.contact_region = s.region_code AND o.placed_at >= '2020-01-01T05:00:00.000000Z'
                  THEN 0 ELSE 1 END
                WHEN p.option_code <> 'standard parcel' THEN 1
                WHEN o.placed_at < '2013-01-01T05:00:00.000000Z'
                  THEN CASE WHEN d.web_order_id IS NULL THEN 0 ELSE 1 END
                WHEN a.contact_region = d.region_code AND a.contact_country = d.country_code
                  THEN 0 ELSE 1 END)
        FROM web_checkout c LEFT JOIN web_order o USING (web_order_id)
        LEFT JOIN web_checkout_contact a USING (checkout_id)
        LEFT JOIN web_checkout_delivery_option p USING (checkout_id)
        LEFT JOIN web_delivery_address d ON d.web_order_id = o.web_order_id
        LEFT JOIN collections r ON r.web_order_id = o.web_order_id
        LEFT JOIN location_address s ON s.location_id = r.location_id
        LEFT JOIN customer_account_mapping m ON m.source_id = o.customer_source_id
            AND m.customer_no = o.customer_no AND m.valid_from <= o.placed_at
            AND (m.valid_to IS NULL OR o.placed_at < m.valid_to)
    """)
    _require(orders == observed == distinct_orders and not invalid,
             "checkout timing, account or destination differs from web order")
    starts = {p.state: p.web_start for p in PLACES.values()}
    for state, first in connection.execute("""
        SELECT a.contact_region, MIN(o.placed_at) FROM web_order o
        JOIN web_checkout c USING (web_order_id) JOIN web_checkout_contact a USING (checkout_id)
        GROUP BY a.contact_region
    """):
        first = datetime.fromisoformat(first) if isinstance(first, str) else first
        _require(state in starts and first.astimezone(ZoneInfo("America/New_York")).year >= starts[state],
                 f"web destination {state} outside service area")
    # Each order now has exactly one checkout. Both line tables key on header and line number.
    lines, observed, invalid = _numbers(connection, """
        SELECT (SELECT COUNT(*) FROM web_order_line), COUNT(*),
               SUM(CASE WHEN c.web_order_id = l.web_order_id AND x.sku = l.sku
                   AND x.selected_qty = l.ordered_qty THEN 0 ELSE 1 END)
        FROM web_checkout_line x LEFT JOIN web_order_line l
          ON x.web_order_id = l.web_order_id AND x.line_no = l.line_no
        LEFT JOIN web_checkout c ON c.checkout_id = x.checkout_id
    """)
    _require(observed == lines and not invalid, "selected items differ from placed order lines")
    return {"web_orders": orders, "web_guests": guest, "pickup_orders": pickup,
            "parcel_destinations": detailed, "region_only_orders": old, "checkout_lines": lines}


def check(connection, postgres: bool):
    """Use the same SQL for SQLite and PostgreSQL and return only portable results."""
    return {**_profiles(connection), **_visits(connection), **_destinations(connection),
            "delivery_states": _localities(connection)}
