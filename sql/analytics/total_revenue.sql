-- Net recognized revenue: delivered/shipped orders with a paid payment, after discounts.
SELECT COALESCE(SUM(o.subtotal - o.discount_amount), 0) AS total_revenue
FROM orders o
JOIN payments p ON p.order_id = o.id AND p.status = 'paid'
WHERE o.status IN ('delivered', 'shipped');
