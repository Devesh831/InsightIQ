-- Proxy: units sold divided by current on-hand units plus units sold.
-- This is not accounting inventory turnover because historical average stock is unavailable.
SELECT p.id, p.name, i.stock_quantity, COALESCE(SUM(oi.quantity), 0) AS units_sold,
       COALESCE(SUM(oi.quantity) FILTER (WHERE o.id IS NOT NULL), 0)::numeric
         / NULLIF(i.stock_quantity + COALESCE(SUM(oi.quantity) FILTER (WHERE o.id IS NOT NULL), 0), 0) AS stock_velocity_proxy
FROM products p
JOIN inventory i ON i.product_id = p.id
LEFT JOIN order_items oi ON oi.product_id = p.id
LEFT JOIN orders o ON o.id = oi.order_id AND o.status IN ('delivered', 'shipped')
GROUP BY p.id, p.name, i.stock_quantity
ORDER BY stock_velocity_proxy DESC NULLS LAST;
