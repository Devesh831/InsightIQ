WITH first_paid_order AS (
  SELECT o.customer_id, MIN(o.ordered_at) AS first_order_at
  FROM orders o JOIN payments p ON p.order_id = o.id AND p.status = 'paid'
  WHERE o.status IN ('delivered', 'shipped')
  GROUP BY o.customer_id
)
SELECT date_trunc('month', o.ordered_at)::date AS order_month,
       COUNT(DISTINCT o.customer_id) FILTER (WHERE date_trunc('month', f.first_order_at) = date_trunc('month', o.ordered_at)) AS new_customers,
       COUNT(DISTINCT o.customer_id) FILTER (WHERE date_trunc('month', f.first_order_at) < date_trunc('month', o.ordered_at)) AS returning_customers
FROM orders o
JOIN payments p ON p.order_id = o.id AND p.status = 'paid'
JOIN first_paid_order f ON f.customer_id = o.customer_id
WHERE o.status IN ('delivered', 'shipped')
GROUP BY date_trunc('month', o.ordered_at)
ORDER BY order_month;
