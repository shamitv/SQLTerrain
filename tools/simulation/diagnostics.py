"""Descriptive metrics from the loaded transaction history, independent of targets."""

from collections import Counter
from datetime import datetime
from functools import lru_cache
from zoneinfo import ZoneInfo

EASTERN = ZoneInfo("America/New_York")


@lru_cache(maxsize=16384)
def _eastern(stamp):
    return datetime.fromisoformat(stamp).astimezone(EASTERN)


def _day(stamp, postgres):
    if postgres:
        return f"CAST({stamp} AT TIME ZONE 'America/New_York' AS DATE)"
    return f"retail_day({stamp})"


def _days(start, end, postgres):
    if postgres:
        return f"({end} - {start})"
    return f"CAST(julianday({end}) - julianday({start}) AS INTEGER)"


def _summary(histogram):
    """Use the first value at or above the requested cumulative rank."""
    observations = sum(histogram.values())
    result = {"observations": observations, "mean": None, "p50": None, "p90": None}
    if observations:
        result["mean"] = round(sum(v * n for v, n in histogram.items()) / observations, 2)
        cumulative = 0
        for value, count in sorted(histogram.items()):
            cumulative += count
            for percentile in (50, 90):
                key = f"p{percentile}"
                if result[key] is None and 100 * cumulative >= percentile * observations:
                    result[key] = value
    return result


def _traffic(db):
    histogram = dict(db.execute("""
        WITH sales AS (
            SELECT store_id, trading_date, COUNT(*) AS receipts
            FROM store_sale_receipt GROUP BY store_id, trading_date
        )
        SELECT COALESCE(s.receipts, 0), COUNT(*)
        FROM store_calendar c LEFT JOIN sales s USING (store_id, trading_date)
        WHERE c.status_code = 'open' GROUP BY 1
    """))
    return {**_summary(histogram), "without_receipts": histogram.get(0, 0)}


def _hours(db, postgres):
    hours = ("CAST(EXTRACT(HOUR FROM placed_at AT TIME ZONE 'America/New_York') AS INTEGER)"
             if postgres else "retail_hour(placed_at)")
    counts = dict(db.execute(f"SELECT {hours}, COUNT(*) FROM web_order GROUP BY 1"))
    return {str(hour).zfill(2): counts.get(hour, 0) for hour in range(24)}


def _repeat(db, postgres):
    """Use distinct shopping days. Web purchases count once upon payment capture.

    Profile resolution uses the date of identification, independently of the day
    a web order was charged. Include only visits in the simulated calendar span.
    """
    paid_on = _day("p.charged_at", postgres)
    deadline = "(first_day + 90)" if postgres else "date(first_day, '+90 days')"
    row = db.execute(f"""
        WITH calendar AS (
            SELECT MIN(trading_date) AS begins, MAX(trading_date) AS ends FROM store_calendar
        ), visits AS (
            SELECT customer_source_id AS source_id, customer_no, sold_at AS identified_at,
                   trading_date AS day FROM store_sale_receipt
            UNION ALL
            SELECT o.customer_source_id, o.customer_no, o.placed_at, {paid_on}
            FROM web_order o JOIN (
                SELECT web_order_id, MIN(charged_at) AS charged_at
                FROM web_payment_charge GROUP BY web_order_id
            ) p USING (web_order_id)
        ), active AS (
            SELECT m.customer_id, v.day,
                   MIN(v.day) OVER (PARTITION BY m.customer_id) AS first_day
            FROM visits v CROSS JOIN calendar c
            LEFT JOIN customer_account_mapping m
              ON m.source_id = v.source_id AND m.customer_no = v.customer_no
             AND m.valid_from <= v.identified_at AND (m.valid_to IS NULL OR v.identified_at < m.valid_to)
            WHERE v.day BETWEEN c.begins AND c.ends
        ), shoppers AS (
            SELECT customer_id, first_day, COUNT(*) AS purchases,
                   MIN(CASE WHEN day > first_day THEN day END) AS next_day
            FROM active GROUP BY customer_id, first_day
        )
        SELECT SUM(CASE WHEN customer_id IS NULL THEN purchases ELSE 0 END),
               COUNT(customer_id),
               SUM(CASE WHEN customer_id IS NOT NULL AND {deadline} <= ends THEN 1 ELSE 0 END),
               SUM(CASE WHEN customer_id IS NOT NULL AND {deadline} <= ends
                         AND next_day <= {deadline} THEN 1 ELSE 0 END)
        FROM shoppers CROSS JOIN calendar
    """).fetchone()
    guests, customers, eligible, repeated = (int(value or 0) for value in row)
    return {"guest_purchases": guests, "identified_customers": customers,
            "incomplete_follow_up": customers - eligible, "eligible_customers": eligible,
            "repeat_customers": repeated, "repeat_pct": round(100 * repeated / eligible, 2) if eligible else None}


def _baskets(db, postgres):
    columns = "source_id, store_id, till_no, trading_date, receipt_no"
    units = dict(db.execute(f"""
        SELECT n, COUNT(*) FROM (
            SELECT SUM(quantity) AS n FROM store_sale_line GROUP BY {columns}
        ) baskets GROUP BY n
    """))
    # PostgreSQL promotes sums of bigint columns to numeric.
    units = {int(value): n for value, n in units.items()}
    price = "CAST(list_price * 100 AS BIGINT)" if postgres else "list_price"
    prices = dict(db.execute(f"SELECT {price}, COUNT(*) FROM price_book_item GROUP BY 1"))
    return {"units_per_store_receipt": _summary(units), "price_book_item_cents": _summary(prices)}


def _intervals(db, postgres):
    parcel_days = _days(_day("accepted", postgres), _day("delivered", postgres), postgres)
    parcels = dict(db.execute(f"""
        WITH scans AS (
            SELECT parcel_id, MIN(CASE WHEN status_code = 'accepted' THEN scanned_at END) AS accepted,
                   MIN(CASE WHEN status_code = 'delivered' THEN scanned_at END) AS delivered
            FROM parcel_tracking_event GROUP BY parcel_id
        )
        SELECT {parcel_days}, COUNT(*) FROM scans GROUP BY 1
    """))
    pending = parcels.pop(None, 0)
    origin = f"COALESCE(l.sale_trading_date, {_day('w.placed_at', postgres)})"
    lag = _days(origin, _day("h.returned_at", postgres), postgres)
    returns = {"store": Counter(), "web": Counter()}
    for channel, days, count in db.execute(f"""
        SELECT CASE WHEN l.web_order_id IS NULL THEN 'store' ELSE 'web' END,
               {lag}, COUNT(*)
        FROM return_line l JOIN return_header h USING (return_id)
        LEFT JOIN web_order w ON w.web_order_id = l.web_order_id GROUP BY 1, 2
    """):
        if days is None or days < 0:
            raise ValueError("missing or negative purchase-to-return interval")
        returns[channel][days] += count
    return {"parcel_transit_days": {**_summary(parcels), "without_delivery_scan": pending},
            "observed_return_line_days": {name: _summary(hist) for name, hist in returns.items()}}


def summarize(connection, postgres: bool):
    """Report Eastern calendar days. Transit and return quantiles use observed events only."""
    if not postgres:
        connection.create_function("retail_day", 1, lambda v: _eastern(v).date().isoformat() if v else None,
                                   deterministic=True)
        connection.create_function("retail_hour", 1, lambda v: _eastern(v).hour, deterministic=True)
    return {"receipts_per_open_store_day": _traffic(connection),
            "repeat_purchase_90_days": _repeat(connection, postgres),
            "web_order_hour_eastern": _hours(connection, postgres),
            **_baskets(connection, postgres), **_intervals(connection, postgres)}
