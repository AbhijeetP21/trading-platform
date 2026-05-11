import axios from "axios";

import type {
  Alert,
  AlertCondition,
  OHLCVBar,
  OrderBook,
  Portfolio,
  PortfolioPnL,
  RiskMetrics,
  RiskSnapshot,
  TickerInfo,
} from "@/types";

const baseURL = import.meta.env.VITE_API_URL || "";

export const http = axios.create({
  baseURL,
  timeout: 5000,
  headers: { "Content-Type": "application/json" },
});

// ---------- Tickers ----------

export async function listTickers(): Promise<TickerInfo[]> {
  const { data } = await http.get<TickerInfo[]>("/api/tickers");
  return data;
}

export type Interval = "1m" | "5m" | "1h" | "1d";

export async function getHistory(
  symbol: string,
  interval: Interval,
): Promise<OHLCVBar[]> {
  const { data } = await http.get<OHLCVBar[]>(
    `/api/tickers/${symbol}/history`,
    { params: { interval } },
  );
  return data;
}

export async function getOrderBook(symbol: string): Promise<OrderBook> {
  const { data } = await http.get<OrderBook>(
    `/api/tickers/${symbol}/orderbook`,
  );
  return data;
}

// ---------- Portfolios ----------

export async function listPortfolios(): Promise<Portfolio[]> {
  const { data } = await http.get<Portfolio[]>("/api/portfolio");
  return data;
}

export async function getPortfolioPnL(id: number): Promise<PortfolioPnL> {
  const { data } = await http.get<PortfolioPnL>(
    `/api/portfolio/${id}/positions`,
  );
  return data;
}

// ---------- Risk ----------

export async function getRisk(id: number): Promise<RiskMetrics> {
  const { data } = await http.get<RiskMetrics>(`/api/portfolio/${id}/risk`);
  return data;
}

export async function getRiskHistory(
  id: number,
  days = 7,
): Promise<RiskSnapshot[]> {
  const { data } = await http.get<RiskSnapshot[]>(
    `/api/portfolio/${id}/risk/history`,
    { params: { days } },
  );
  return data;
}

// ---------- Alerts ----------

export async function listAlerts(onlyActive = false): Promise<Alert[]> {
  const { data } = await http.get<Alert[]>("/api/alerts", {
    params: { only_active: onlyActive },
  });
  return data;
}

export async function createAlert(payload: {
  symbol: string;
  condition_type: AlertCondition;
  threshold: number;
  window_seconds?: number | null;
}): Promise<Alert> {
  const { data } = await http.post<Alert>("/api/alerts", payload);
  return data;
}

export async function deleteAlert(id: number): Promise<void> {
  await http.delete(`/api/alerts/${id}`);
}
