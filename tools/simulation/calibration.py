"""Historical calibration from loaded records, independent of traffic and pricing code."""

from calendar import isleap
from collections import Counter
from datetime import datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from .market import END, ONLINE, PRICES, SALES, START

YEARS = range(START.year + 1, END.year + 1)
EASTERN = ZoneInfo("America/New_York")
MIN_RECEIPTS = 20_000
MIN_PURCHASES = 5_000
MIN_COVERAGE_PCT = 80


def _cents(expression, postgres):
    return f"CAST(({expression}) * 100 AS BIGINT)" if postgres else f"({expression})"


def _local_month(timestamp):
    return datetime.fromisoformat(timestamp).astimezone(EASTERN).date().isoformat()[:7]


def _month(expression, postgres):
    if postgres:
        return f"to_char({expression} AT TIME ZONE 'America/New_York', 'YYYY-MM')"
    return f"alder_local_month({expression})"


def _cohorts(connection):
    """Temporary closures retain a scheduled date. Never infer tenure from first purchase."""
    stores = list(connection.execute("""
        SELECT location_id, opened_on, closed_on FROM location WHERE location_type = 'store'
        ORDER BY location_id"""))
    calendar = {(store, int(year)): int(days) for store, year, days in connection.execute("""
        SELECT store_id, substr(CAST(trading_date AS TEXT), 1, 4), count(*)
        FROM store_calendar GROUP BY 1, 2""")}
    cohorts, missing = {}, set()
    for year in YEARS:
        members = []
        for store, opened, closed in stores:
            if str(opened) > f"{year - 1}-01-01" or (closed and str(closed) <= f"{year}-12-31"):
                continue
            members.append(store)
            for y in (year - 1, year):
                if calendar.get((store, y), 0) != 365 + isleap(y):
                    missing.add((store, y))
        cohorts[year] = members
    return cohorts, sorted(missing), {s: int(str(start)[:4]) for s, start, _ in stores}


def _growth_bridge(connection, openings, cohorts, store, web):
    """Partition the annual change in consolidated sales by the business that earned it."""
    regional = {store_id for store_id, in connection.execute(
        "SELECT DISTINCT store_id FROM store_register WHERE source_id = 'regional_pos'")}
    totals, by_store, online = Counter(), Counter(), Counter()
    for (site, year, _), cents in store.items():
        totals[year] += cents
        by_store[site, year] += cents
    for (year, _), cents in web.items():
        totals[year] += cents
        online[year] += cents
    result = {}
    for year in YEARS:
        members = set(cohorts[year])
        delta = Counter()
        for site, opened in openings.items():
            if site in members:
                group = "comparable"
            elif opened == year:
                group = "acquired" if site in regional else "new"
            else:
                group = "exit_or_partial"
            delta[group] += by_store[site, year] - by_store[site, year - 1]
        delta["web"] = online[year] - online[year - 1]
        change = totals[year] - totals[year - 1]
        result[str(year)] = {
            "prior_total_cents": totals[year - 1], "total_cents": totals[year],
            "change_cents": change, "growth_pct": _round(_pct(change, totals[year - 1])),
            "prior_web_cents": online[year - 1], "web_cents": online[year],
            "contributions_cents": {k: delta[k] for k in (
                "comparable", "new", "acquired", "exit_or_partial", "web")},
            "residual_cents": change - sum(delta.values()),
        }
    return result


def _store_sales(connection, postgres):
    """Additive streams avoid multiplying tax by the number of split tenders."""
    net, receipts = Counter(), Counter()
    for table, expression, sign in (
        ("store_sale_receipt", None, 1),
        ("store_receipt_tender", "settled_amount - change_amount", 1),
        ("store_receipt_tax", "tax_amount", -1),
    ):
        metric = "count(*)" if expression is None else f"sum({_cents(expression, postgres)})"
        for store, ym, value in connection.execute(f"""
                SELECT store_id, substr(CAST(trading_date AS TEXT), 1, 7), {metric}
                FROM {table} GROUP BY 1, 2"""):
            target = receipts if expression is None else net
            target[store, int(ym[:4]), int(ym[5:])] += sign * int(value)
    return net, receipts


def _web_sales(connection, postgres):
    """Revenue by fulfilled unit. Count each purchase once even across split quarters."""
    amount = _cents("l.net_merchandise_amount", postgres)
    rows = connection.execute(f"""
        WITH issued AS (
            SELECT a.web_order_id, a.order_line_no, {_month("s.shipped_at", postgres)} AS ym,
                   a.shipped_qty AS qty
            FROM outbound_shipment_line a JOIN outbound_shipment s USING (shipment_id)
            UNION ALL
            SELECT r.web_order_id, r.order_line_no, {_month("p.picked_up_at", postgres)}, p.picked_up_qty
            FROM web_order_pickup p JOIN web_order_reservation r USING (reservation_id)
        ), by_month AS (
            SELECT web_order_id, order_line_no, ym, sum(qty) AS qty
            FROM issued GROUP BY 1, 2, 3
        ), running AS (
            SELECT web_order_id, order_line_no, ym, qty,
                   CAST(sum(qty) OVER (PARTITION BY web_order_id, order_line_no ORDER BY ym) AS BIGINT) AS units,
                   row_number() OVER (PARTITION BY web_order_id ORDER BY ym, order_line_no) AS issue_no
            FROM by_month
        )
        SELECT a.ym,
               sum({amount} * a.units / l.ordered_qty -
                   {amount} * (a.units - CAST(a.qty AS BIGINT)) / l.ordered_qty),
               sum(CASE WHEN issue_no = 1 THEN 1 ELSE 0 END)
        FROM running a JOIN web_order_line l
          ON l.web_order_id = a.web_order_id AND l.line_no = a.order_line_no
        GROUP BY 1""")
    net, orders = Counter(), Counter()
    for ym, value, count in rows:
        key = int(ym[:4]), int(ym[5:])
        net[key] = int(value)
        orders[key] = int(count)
    return net, orders


def _deduct_returns(connection, postgres, store_net, web_net):
    """One journal total per refund. Attribute by original sale, never by return location."""
    amount = _cents("l.debit_amount - l.credit_amount", postgres)
    # A mixed-origin return cannot be allocated from a refund-level journal alone.
    rows = connection.execute(f"""
        WITH origins AS (
            SELECT return_id, min(sale_store_id) AS store_id,
              CASE WHEN count(web_order_id) = count(*) THEN 'web'
                   WHEN count(sale_store_id) = count(*) AND min(sale_store_id) = max(sale_store_id)
                   THEN 'store' ELSE 'unknown' END AS channel
            FROM return_line GROUP BY return_id
        ), credits AS (
            SELECT e.refund_id, sum({amount}) AS merchandise
            FROM ledger_entry e JOIN ledger_line l USING (entry_id)
            WHERE l.account_code = 'sales_returns' AND e.refund_id IS NOT NULL GROUP BY e.refund_id
        )
        SELECT o.channel, o.store_id, {_month("r.refunded_at", postgres)}, sum(c.merchandise),
               count(*) - count(c.merchandise), count(*)
        FROM refund r LEFT JOIN origins o USING (return_id) LEFT JOIN credits c USING (refund_id)
        GROUP BY 1, 2, 3""")
    unknown = 0
    for channel, store, ym, cents, missing, total in rows:
        year, month = int(ym[:4]), int(ym[5:])
        if channel == "web":
            web_net[year, month] -= int(cents or 0)
        elif channel == "store":
            store_net[store, year, month] -= int(cents or 0)
        else:
            unknown += int(total)
            continue
        unknown += int(missing)
    return unknown


def _prices(connection, postgres):
    """One regular price per SKU per December close, regardless of how many stores list it."""
    closes = ", ".join(f"({y}, '{y}-12-31')" for y in range(START.year, END.year + 1))
    cents = _cents("i.list_price", postgres)
    rows = connection.execute(f"""
        WITH closes(y, as_of) AS (VALUES {closes}), versions AS MATERIALIZED (
            SELECT c.y, c.as_of, v.version_id
            FROM closes c JOIN price_book_version v
              ON CAST(v.effective_from AS TEXT) <= c.as_of
             AND (v.effective_to IS NULL OR CAST(v.effective_to AS TEXT) > c.as_of)
            JOIN price_book b USING (price_book_id)
            JOIN location t ON t.location_id = b.location_id AND t.location_type = 'store'
        ), retired AS (
            SELECT sku, min(occurred_on) AS retired_on FROM product_lifecycle_event
            WHERE milestone = 'retired' GROUP BY sku
        )
        SELECT c.y, i.sku, min({cents}), max({cents})
        FROM versions c JOIN price_book_item i USING (version_id)
        LEFT JOIN retired r ON r.sku = i.sku
        WHERE r.retired_on IS NULL OR CAST(r.retired_on AS TEXT) > c.as_of
        GROUP BY 1, 2""")
    prices, conflicts = {}, 0
    for year, sku, low, high in rows:
        if low == high and low > 0:
            prices[year, sku] = int(low)
        else:
            conflicts += 1
    return prices, conflicts


def _basket(connection, postgres):
    """Fixed prior-year spend weights. Unmapped spend remains in the coverage denominator."""
    prices, conflicts = _prices(connection, postgres)
    gross = _cents("""CASE WHEN l.source_id = 'alder_pos' AND l.trading_date < '2016-06-01'
                          THEN l.line_amount ELSE l.line_amount + coalesce(l.discount_amount, 0) END""", postgres)
    rows = connection.execute(f"""
        SELECT substr(CAST(l.trading_date AS TEXT), 1, 4), m.sku, sum({gross})
        FROM store_sale_line l LEFT JOIN product_mapping m
          ON m.source_id = l.source_id AND m.local_item_code = l.local_item_code
         AND m.valid_from <= l.trading_date AND (m.valid_to IS NULL OR m.valid_to > l.trading_date)
        WHERE l.trading_date < '{END.year}-01-01'
        GROUP BY 1, 2 ORDER BY 1, 2""")
    spend, covered, weighted, matched = Counter(), Counter(), Counter(), Counter()
    for base, sku, gross in rows:
        year = int(base) + 1
        spend[year] += int(gross)
        old, new = prices.get((year - 1, sku)), prices.get((year, sku))
        if old and new:
            covered[year] += int(gross)
            weighted[year] += Decimal(int(gross) * (new - old)) / old
            matched[year] += 1
    return spend, covered, weighted, matched, conflicts


def _pct(numerator, denominator):
    return Decimal(numerator) * 100 / denominator if denominator > 0 else None


def _round(value):
    return None if value is None else float(round(value, 6))


def _point(observed, target, tolerance, sufficient, **sample):
    error = observed - target if observed is not None else None
    return {"observed_pct": _round(observed), "target_pct": _round(target),
            "error_pp": _round(error), "tolerance_pp": tolerance, **sample,
            "sufficient": sufficient,
            "passed": sufficient and error is not None and abs(error) <= Decimal(str(tolerance))}


def measure(connection, postgres: bool):
    """Measure 2003–2025 in a caller-supplied snapshot with the warehouse schema on path."""
    cohorts, missing, openings = _cohorts(connection)
    store, receipts = _store_sales(connection, postgres)
    if not postgres:
        connection.create_function("alder_local_month", 1, _local_month, deterministic=True)
    try:
        web, orders = _web_sales(connection, postgres)
        unknown = _deduct_returns(connection, postgres, store, web)
    finally:
        if not postgres:
            connection.create_function("alder_local_month", 1, None)
    spend, covered, weighted, matched, conflicts = _basket(connection, postgres)
    growth, monthly, cpi, online = {}, {}, {}, {}
    chain_net, chain_count = Counter(), Counter()
    for (_, year, month), amount in store.items():
        chain_net[year, month] += amount
    for (_, year, month), count in receipts.items():
        chain_count[year, month] += count
    months = range(1, 13)
    for year in YEARS:
        cohort = cohorts[year]

        def annual(values, y):
            return sum(values[s, y, m] for s in cohort for m in months)

        prior, current = annual(store, year - 1), annual(store, year)
        n0, n1 = annual(receipts, year - 1), annual(receipts, year)
        market0 = sum(SALES[year - 1, m] for m in months)
        market1 = sum(SALES[year, m] for m in months)
        enough = min(n0, n1) >= MIN_RECEIPTS
        growth[str(year)] = _point(
            _pct(current - prior, prior), _pct(market1 - market0, market0), 2, enough,
            stores=len(cohort), prior_receipts=n0, receipts=n1,
            prior_net_cents=prior, net_cents=current)
        for month in months:
            actual = sum(store[s, year, month] for s in cohort)
            monthly[f"{year}-{month:02}"] = _point(
                _pct(actual, current), _pct(SALES[year, month], market1), 1, enough, net_cents=actual)
        old, new = PRICES[year - 1, 12], PRICES[year, 12]
        coverage = _pct(covered[year], spend[year])
        cpi[str(year)] = _point(
            _pct(weighted[year], covered[year]), _pct(new - old, old), 2,
            coverage is not None and coverage >= MIN_COVERAGE_PCT,
            matched_skus=matched[year], coverage_pct=_round(coverage),
            base_spend_cents=spend[year], covered_spend_cents=covered[year])
        if year < 2012:
            continue
        for q, first in enumerate((1, 4, 7, 10), 1):
            quarter = range(first, first + 3)
            web_sales = sum(web[year, m] for m in quarter)
            store_sales = sum(chain_net[year, m] for m in quarter)
            purchases = sum(orders[year, m] + chain_count[year, m] for m in quarter)
            online[f"{year}-Q{q}"] = _point(
                _pct(web_sales, web_sales + store_sales), Decimal(ONLINE[year, first]) / 100,
                1.5, purchases >= MIN_PURCHASES, purchases=purchases,
                web_net_cents=web_sales, store_net_cents=store_sales)
    metrics = {"comparable_store_growth": growth, "monthly_share": monthly,
               "fixed_basket_cpi": cpi, "web_share": online}
    bridge = _growth_bridge(connection, openings, cohorts, store, web)
    diagnostics = {
        "growth_bridge": bridge,
        "incomplete_store_years": [list(pair) for pair in missing],
        "unallocated_refunds": unknown, "ambiguous_december_prices": conflicts,
        "insufficient_samples": {key: sum(not p["sufficient"] for p in group.values())
                                 for key, group in metrics.items()},
        "failed_points": {key: sum(not p["passed"] for p in group.values())
                          for key, group in metrics.items()},
    }
    passed = not (missing or unknown or conflicts or any(diagnostics["failed_points"].values())
                  or any(item["residual_cents"] for item in bridge.values()))
    return {"passed": passed, "metrics": metrics, "diagnostics": diagnostics}


def observed_inventory(connection, postgres: bool):
    """Annual summaries on observed daily rows only. Missing snapshots never imply zero."""
    rows = connection.execute("""
        WITH stock AS (
            SELECT store_id, trading_date, count(*) AS articles, sum(on_hand_qty) AS units,
                   sum(CASE WHEN on_hand_qty = 0 THEN 1 ELSE 0 END) AS zeros
            FROM store_inventory_daily GROUP BY store_id, trading_date
        )
        SELECT substr(CAST(trading_date AS TEXT), 1, 4), count(DISTINCT store_id), count(*),
               sum(articles), sum(units), sum(zeros)
        FROM stock GROUP BY 1 ORDER BY 1""")
    return {year: {"stores": int(stores), "store_days": int(days), "sku_days": int(articles),
                   "units_per_observed_store_day": _round(Decimal(units) / int(days)),
                   "units_per_observed_sku_day": _round(Decimal(units) / int(articles)),
                   "zero_sku_days_pct": _round(_pct(zeros, int(articles)))}
            for year, stores, days, articles, units, zeros in rows}
