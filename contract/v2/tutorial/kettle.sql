WITH cases AS (
    SELECT l.*,
           CASE WHEN l.trading_date < '2016-06-01'
                THEN l.line_amount - l.discount_amount ELSE l.line_amount END AS merchandise_net
    FROM store_sale_line AS l
    WHERE l.source_id = 'alder_pos' AND l.store_id = 17 AND l.till_no = '02'
      AND ((l.trading_date = '2016-05-31' AND l.receipt_no = '1049')
        OR (l.trading_date = '2016-06-01' AND l.receipt_no = '1008'))
)
SELECT trading_date, line_amount, discount_amount, merchandise_net
FROM cases
ORDER BY trading_date, line_no;
