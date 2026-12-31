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
export type Campaign = { id: number; name: string; channel: string; spend: number; paid_orders: number; revenue: number; roas: number | null }
export type AssistantResponse = {
  question: string; sql: string; mode: string
  validation: { valid: boolean; message: string }
  execution: { status: string; row_count: number; truncated: boolean; message?: string }
  columns: string[]; rows: Record<string, string | number | boolean | null>[]
  chart: { type: string; x: string; y: string } | null
  explanation: string; explanation_source: string
}
export type QueryHistoryItem = { id: number; question: string; sql: string | null; mode: string; status: string; row_count: number; created_at: string }
