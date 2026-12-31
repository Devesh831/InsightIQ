SELECT AVG(o.subtotal - o.discount_amount) AS average_order_value
FROM orders o
JOIN payments p ON p.order_id = o.id AND p.status = 'paid'
WHERE o.status IN ('delivered', 'shipped');
