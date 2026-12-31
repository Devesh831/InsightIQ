SELECT p.category, SUM(oi.quantity * oi.unit_price) AS gross_line_revenue,
       SUM(oi.quantity) AS units_sold, COUNT(DISTINCT o.id) AS orders
FROM products p
JOIN order_items oi ON oi.product_id = p.id
JOIN orders o ON o.id = oi.order_id AND o.status IN ('delivered', 'shipped')
JOIN payments pay ON pay.order_id = o.id AND pay.status = 'paid'
GROUP BY p.category
ORDER BY gross_line_revenue DESC;
