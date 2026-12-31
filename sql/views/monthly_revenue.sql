CREATE OR REPLACE VIEW v_monthly_revenue AS
SELECT date_trunc('month', o.ordered_at)::date AS revenue_month,
       SUM(o.subtotal - o.discount_amount) AS net_revenue,
       COUNT(DISTINCT o.id) AS paid_orders,
       COUNT(DISTINCT o.customer_id) AS purchasing_customers
FROM orders o
JOIN payments p ON p.order_id = o.id AND p.status = 'paid'
WHERE o.status IN ('delivered', 'shipped')
GROUP BY date_trunc('month', o.ordered_at)::date;
