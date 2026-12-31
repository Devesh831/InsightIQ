SELECT p.id, p.sku, p.name, p.category, i.stock_quantity, i.reorder_point
FROM products p JOIN inventory i ON i.product_id = p.id
WHERE i.stock_quantity <= i.reorder_point
ORDER BY i.stock_quantity, p.name;
