WITH paid_orders AS (
  SELECT o.customer_id, COUNT(*) AS order_count
  FROM orders o JOIN payments p ON p.order_id = o.id AND p.status = 'paid'
  WHERE o.status IN ('delivered', 'shipped')
  GROUP BY o.customer_id
)
SELECT COUNT(*) FILTER (WHERE order_count > 1)::numeric / NULLIF(COUNT(*), 0) AS repeat_purchase_rate,
       COUNT(*) FILTER (WHERE order_count > 1) AS repeat_customers,
       COUNT(*) AS customers_with_paid_orders
FROM paid_orders;
