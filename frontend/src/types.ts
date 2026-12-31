export type PageId = 'overview' | 'sales' | 'customers' | 'products' | 'inventory' | 'marketing' | 'assistant' | 'pipeline'
export type Overview = {
  kpis: { revenue: number; orders: number; customers: number; average_order_value: number }
  monthly_revenue: { month: string; revenue: number; growth: number | null }[]
  category_revenue: { category: string; revenue: number }[]
  top_products: { id: number; name: string; category: string; units_sold: number; revenue: number }[]
  synthetic_data: boolean
}
export type Product = { id: number; sku: string; name: string; category: string; unit_price: number; units_sold: number; revenue: number }
export type InventoryPayload = { current_units: number; inventory_value: number; low_stock_count: number; low_stock: { product_id: number; name: string; category: string; stock_quantity: number; reorder_point: number }[] }
export type Campaign = { id: number; name: string; channel: string; spend: number; impressions: number; clicks: number; conversions: number; paid_orders: number; revenue: number; roas: number | null }
export type SalesPayload = { summary: { revenue: number; orders: number; average_order_value: number }; revenue_basis: string; monthly_revenue: { month: string; revenue: number; orders: number }[]; categories: { category: string; units: number; revenue: number; orders: number }[] }
export type AssistantResponse = {
  question: string; sql: string; mode: string
  validation: { valid: boolean; message: string }
  execution: { status: string; row_count: number; truncated: boolean; message?: string }
  columns: string[]; rows: Record<string, string | number | boolean | null>[]
  chart: { type: string; x: string; y: string } | null
  explanation: string; explanation_source: string
}
export type QueryHistoryItem = { id: number; question: string; sql: string | null; mode: string; status: string; row_count: number; created_at: string }
export type CustomerAnalytics = {
  as_of_date: string | null
  summary: { customers_with_orders: number; repeat_purchase_rate: number; repeat_customers?: number; new_customers?: number; at_risk_customers?: number; customer_revenue?: number }
  segments: { segment: string; customers: number; revenue: number; average_spend: number; average_frequency: number; revenue_share: number }[]
  customers: { customer_id: number; recency_days: number; frequency: number; monetary: number; r_score: number; f_score: number; m_score: number; segment: string; churn_risk: string }[]
}
export type ForecastPayload = {
  product_id: number | null; product_name: string | null
  historical: { month: string; units: number; kind: string }[]
  forecast: { month: string; units: number; kind: string }[]
  evaluation: { method: string; mae: number | null; rmse: number | null; holdout_months: number }
  message: string
}
