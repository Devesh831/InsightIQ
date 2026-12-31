CREATE OR REPLACE VIEW v_product_performance AS
SELECT p.id AS product_id, p.sku, p.name, p.category,
       SUM(oi.quantity) AS units_sold,
       SUM(oi.quantity * oi.unit_price) AS gross_line_revenue,
       SUM(oi.quantity * p.unit_cost) AS estimated_cogs
FROM products p
JOIN order_items oi ON oi.product_id = p.id
JOIN orders o ON o.id = oi.order_id AND o.status IN ('delivered', 'shipped')
JOIN payments pay ON pay.order_id = o.id AND pay.status = 'paid'
GROUP BY p.id, p.sku, p.name, p.category;
