WITH monthly AS (
  SELECT revenue_month, net_revenue,
         LAG(net_revenue) OVER (ORDER BY revenue_month) AS previous_month_revenue
  FROM v_monthly_revenue
)
SELECT revenue_month, net_revenue, previous_month_revenue,
       CASE WHEN previous_month_revenue = 0 THEN NULL
            ELSE (net_revenue - previous_month_revenue) / previous_month_revenue END AS growth_rate
FROM monthly
ORDER BY revenue_month;
