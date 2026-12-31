SELECT c.id, c.name, c.channel, c.spend,
       COUNT(DISTINCT o.id) FILTER (WHERE p.id IS NOT NULL) AS attributed_paid_orders,
       COALESCE(SUM(o.subtotal - o.discount_amount) FILTER (WHERE p.id IS NOT NULL), 0) AS attributed_revenue,
       COALESCE(SUM(o.subtotal - o.discount_amount) FILTER (WHERE p.id IS NOT NULL), 0) / NULLIF(c.spend, 0) AS revenue_roas
FROM marketing_campaigns c
LEFT JOIN orders o ON o.campaign_id = c.id AND o.status IN ('delivered', 'shipped')
LEFT JOIN payments p ON p.order_id = o.id AND p.status = 'paid'
GROUP BY c.id, c.name, c.channel, c.spend
ORDER BY revenue_roas DESC NULLS LAST;
