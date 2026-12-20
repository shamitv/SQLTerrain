"""Compare source eligibility with observed records, independent of row counts per profile."""

from ..warehouse_contract import _require


def coverage(connection):
    def rows(statement):
        return [[str(era), int(n), int(captured), int(missing), int(early)]
                for era, n, captured, missing, early in connection.execute(statement)]

    def by_era(observations):
        return rows(f"""
            WITH evidence AS ({observations}), periods AS (
                SELECT CASE WHEN day_key<'2009-01-01' THEN '2002-08'
                            WHEN day_key<'2015-01-01' THEN '2009-14'
                            WHEN day_key<'2020-01-01' THEN '2015-19' ELSE '2020-25' END AS era,
                       eligible,observed FROM evidence
            )
            SELECT era,sum(eligible),sum(eligible*observed),sum(eligible*(1-observed)),
                   sum((1-eligible)*observed) FROM periods GROUP BY era ORDER BY era""")

    def year(stamp):
        # Winter midnight in the Eastern time zone is 05:00 UTC.
        return f"""CASE WHEN {stamp}<'2009-01-01T05:00:00.000000Z' THEN '2002-01-01'
                      WHEN {stamp}<'2015-01-01T05:00:00.000000Z' THEN '2009-01-01'
                      WHEN {stamp}<'2020-01-01T05:00:00.000000Z' THEN '2015-01-01'
                      ELSE '2020-01-01' END"""

    # Materialize reverse lookups on non-key columns so SQLite can build
    # transient indexes. Preserve each intake and reservation observation.
    result = {
        "nightly_store_days": by_era("""
            SELECT c.trading_date AS day_key,CASE WHEN c.trading_date>=l.stock_feed_from THEN 1 ELSE 0 END AS eligible,
                   CASE WHEN d.store_id IS NULL THEN 0 ELSE 1 END AS observed FROM store_calendar c
            JOIN location l ON c.store_id=l.location_id
            LEFT JOIN (SELECT DISTINCT store_id,trading_date FROM store_inventory_daily) d
                USING (store_id,trading_date)"""),
        "month_end_store_counts": by_era("""
            WITH calendar AS (
                SELECT store_id,max(trading_date) AS day_key FROM store_calendar
                GROUP BY store_id,substr(CAST(trading_date AS TEXT),1,7)
            )
            SELECT day_key,1 AS eligible,CASE WHEN m.store_id IS NULL THEN 0 ELSE 1 END AS observed
            FROM calendar c LEFT JOIN (SELECT DISTINCT store_id,count_date FROM store_inventory_monthly) m
              ON m.store_id=c.store_id AND m.count_date=c.day_key"""),
        "order_destinations": by_era(f"""
            SELECT {year("w.placed_at")} AS day_key,
                   CASE WHEN w.placed_at>='2013-01-01T05:00:00.000000Z' AND r.web_order_id IS NULL THEN 1 ELSE 0 END AS eligible,
                   CASE WHEN a.web_order_id IS NULL THEN 0 ELSE 1 END AS observed
            FROM web_order w LEFT JOIN web_delivery_address a USING(web_order_id)
            LEFT JOIN (SELECT DISTINCT web_order_id FROM web_order_reservation) r USING(web_order_id)"""),
        "return_intakes": by_era(f"""
            WITH checks AS MATERIALIZED (SELECT return_id FROM return_condition_check)
            SELECT {year("h.returned_at")} AS day_key,
                   CASE WHEN h.returned_at>='2020-01-01T05:00:00.000000Z' THEN 1 ELSE 0 END AS eligible,
                   CASE WHEN c.return_id IS NULL THEN 0 ELSE 1 END AS observed
            FROM return_header h LEFT JOIN checks c USING(return_id)"""),
    }
    for name, eras in result.items():
        for era, _, _, missing, early in eras:
            exception = name == "nightly_store_days" and era == "2015-19"
            _require(not early and missing == int(exception), f"{name}: coverage differs for {era}")
    invalid = connection.execute("""
        WITH reservations AS MATERIALIZED (SELECT web_order_id,reservation_id FROM web_order_reservation)
        SELECT COUNT(*) FROM web_order o LEFT JOIN reservations r USING(web_order_id)
        WHERE o.placed_at<'2011-01-01T05:00:00.000000Z'
           OR (r.reservation_id IS NOT NULL AND o.placed_at<'2020-01-01T05:00:00.000000Z')
        """).fetchone()[0]
    _require(not invalid, "order or store pickup predates rollout")
    return {"columns": ["era", "eligible", "captured", "missing", "premature"], "sources": result}
