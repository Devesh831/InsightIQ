SELECT c.id AS customer_id, c.first_name, c.last_name,
       SUM(o.subtotal - o.discount_amount) AS lifetime_value,
       COUNT(o.id) AS paid_orders
FROM customers c
JOIN orders o ON o.customer_id = c.id AND o.status IN ('delivered', 'shipped')
JOIN payments p ON p.order_id = o.id AND p.status = 'paid'
GROUP BY c.id, c.first_name, c.last_name
ORDER BY lifetime_value DESC;
