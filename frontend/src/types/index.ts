// TypeScript types mirroring the Pydantic schemas in
// backend/app/schemas/*. Kept in one file so cross-references
// stay stable.

export interface TickResponse {
  symbol: string;
  ts: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  vwap: number;
  bid: number;
  ask: number;
  server_ts: number;
}

export interface OHLCVBar {
  ts: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume: number;
  vwap: number;
}

export interface TickerInfo {
  symbol: string;
  sector: string;
  latest_quote: TickResponse | null;
}

export interface OrderBookLevel {
  price: number;
  size: number;
}

export interface OrderBook {
  symbol: string;
  bids: OrderBookLevel[];
  asks: OrderBookLevel[];
  server_ts: number;
}

export interface PositionWithPnL {
  symbol: string;
  quantity: number;
  avg_cost: number;
  current_price: number | null;
  market_value: number | null;
  unrealized_pnl: number | null;
  unrealized_pnl_pct: number | null;
}

export interface PortfolioPnL {
  portfolio_id: number;
  name: string;
  positions: PositionWithPnL[];
  total_market_value: number;
  total_cost_basis: number;
  total_unrealized_pnl: number;
  total_unrealized_pnl_pct: number;
  by_symbol: Record<string, number>;
  by_sector: Record<string, number>;
  server_ts: number;
}

export interface Portfolio {
  id: number;
  name: string;
  description: string | null;
  created_at: string;
}

export interface RiskMetrics {
  portfolio_id: number;
  var_95: number | null;
  var_99: number | null;
  sharpe: number | null;
  max_drawdown: number | null;
  beta: number | null;
  calculated_at: string;
  lookback_days: number;
}

export interface RiskSnapshot {
  id: number;
  portfolio_id: number;
  var_95: number | null;
  var_99: number | null;
  sharpe: number | null;
  max_drawdown: number | null;
  beta: number | null;
  calculated_at: string;
}

export type AlertCondition =
  | "price_above"
  | "price_below"
  | "percent_change"
  | "volume_spike";

export interface Alert {
  id: number;
  symbol: string;
  condition_type: AlertCondition;
  threshold: string; // Decimal serialized
  window_seconds: number | null;
  is_active: boolean;
  triggered_at: string | null;
  created_at: string;
}

export interface AlertFiredEvent {
  id: number;
  symbol: string;
  condition_type: string;
  threshold: number;
  triggered_at: string;
  triggered_price: number;
  server_ts: number;
}
