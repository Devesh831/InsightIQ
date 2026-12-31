# Customer intelligence

## RFM segmentation

Only delivered or shipped orders with paid payments contribute. For each customer with recognized orders:

- **Recency:** whole days between the latest paid order date plus one day and that customer's latest paid order.
- **Frequency:** count of recognized paid orders.
- **Monetary:** cumulative recognized net order revenue (`subtotal - discount_amount`).

Each measure is ranked into five relative quintile buckets within the current dataset. Tied values receive the average rank, so customers tied on a measure stay in the same score bucket. Lower recency ranks receive higher R scores; larger frequency and monetary ranks receive higher F and M scores. Segments are assigned with priority: Champions (R≥4, F≥4), At Risk (R≤2, F≥2), Loyal Customers (F≥4), Potential Loyalists (R≥4, F≥2), otherwise Hibernating. Segment revenue contribution is segment monetary value divided by total customer monetary value.

The `as_of_date` is one day after the latest recognized order in the data. The new-customer count is customers whose first recognized order occurred in the latest order's calendar month. Repeat purchase rate is customers with more than one recognized order divided by customers with at least one.

## Churn signal

The dashboard labels a customer high risk at 90 or more days since the last paid order, moderate at 60–89 days, and low below 60 days, using the dataset `as_of_date`. This is a recency rule, not a trained churn probability.

## Demand forecast

The forecast is a three-month moving-average baseline. Product demand is monthly units on paid delivered/shipped orders; missing months in the observed span are zero-filled. A walk-forward holdout of up to the latest three months reports MAE and RMSE from actual held-out values. The future baseline uses the latest three observations, then recursively includes its own estimates. No model accuracy is claimed beyond those computed errors. A small/empty history produces an explicit insufficient-history message.
