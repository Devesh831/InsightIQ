SELECT p.id, p.name, p.category, SUM(oi.quantity) AS units_sold,
       SUM(oi.quantity * oi.unit_price) AS gross_line_revenue,
       RANK() OVER (ORDER BY SUM(oi.quantity) DESC) AS units_rank
FROM products p
JOIN order_items oi ON oi.product_id = p.id
JOIN orders o ON o.id = oi.order_id AND o.status IN ('delivered', 'shipped')
JOIN payments pay ON pay.order_id = o.id AND pay.status = 'paid'
GROUP BY p.id, p.name, p.category
ORDER BY units_sold DESC
LIMIT 20;
