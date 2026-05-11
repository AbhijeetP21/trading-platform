import { useEffect, useState } from "react";
import { LineChart, Line, XAxis, YAxis, ResponsiveContainer, Tooltip } from "recharts";

import { getRisk, getRiskHistory, listPortfolios } from "@/api/rest";
import type { Portfolio, RiskMetrics, RiskSnapshot } from "@/types";

function fmt(n: number | null | undefined, digits = 4): string {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  return n.toLocaleString(undefined, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

function MetricCard({
  label, value, unit, accent,
}: {
  label: string;
  value: number | null;
  unit?: string;
  accent?: "good" | "bad" | "neutral";
}) {
  const color =
    accent === "good"
      ? "text-up"
      : accent === "bad"
      ? "text-down"
      : "text-accent";
  return (
    <div className="bg-panel border border-border rounded p-3">
      <div className="text-[10px] uppercase text-muted tracking-wider">
        {label}
      </div>
      <div className={"text-2xl font-mono mt-1 " + color}>
        {fmt(value, label === "Beta" ? 2 : 4)}
        {unit && <span className="text-sm text-muted ml-1">{unit}</span>}
      </div>
    </div>
  );
}

function HistoryChart({ data, dataKey, color }: {
  data: { ts: string; value: number | null }[];
  dataKey: string;
  color: string;
}) {
  return (
    <div className="h-32">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data}>
          <XAxis dataKey="ts" hide />
          <YAxis hide domain={["auto", "auto"]} />
          <Tooltip
            contentStyle={{
              background: "#161b22",
              border: "1px solid #30363d",
              fontSize: 12,
            }}
            labelStyle={{ color: "#8b949e" }}
          />
          <Line
            type="monotone"
            dataKey="value"
            stroke={color}
            strokeWidth={2}
            dot={false}
            isAnimationActive={false}
            name={dataKey}
          />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}

export default function RiskPanel() {
  const [portfolios, setPortfolios] = useState<Portfolio[]>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [metrics, setMetrics] = useState<RiskMetrics | null>(null);
  const [history, setHistory] = useState<RiskSnapshot[]>([]);

  useEffect(() => {
    listPortfolios().then((ps) => {
      setPortfolios(ps);
      if (ps.length > 0) setSelected(ps[0].id);
    });
  }, []);

  useEffect(() => {
    if (selected === null) return;
    Promise.all([getRisk(selected), getRiskHistory(selected, 7)]).then(
      ([m, h]) => {
        setMetrics(m);
        setHistory(h);
      },
    );
  }, [selected]);

  if (portfolios.length === 0) {
    return <div className="p-4 text-sm text-muted">No portfolios yet.</div>;
  }

  const toSeries = (
    key: "var_95" | "var_99" | "sharpe" | "max_drawdown" | "beta",
  ) =>
    history.map((s) => ({
      ts: s.calculated_at.slice(11, 16),
      value: s[key],
    }));

  return (
    <div className="p-4">
      <select
        value={selected ?? ""}
        onChange={(e) => setSelected(Number(e.target.value))}
        className="bg-panel border border-border rounded px-2 py-1 text-sm mb-3"
      >
        {portfolios.map((p) => (
          <option key={p.id} value={p.id}>{p.name}</option>
        ))}
      </select>

      <div className="grid grid-cols-5 gap-2 mb-4">
        <MetricCard label="VaR 95%" value={metrics?.var_95 ?? null} unit="$" accent="bad" />
        <MetricCard label="VaR 99%" value={metrics?.var_99 ?? null} unit="$" accent="bad" />
        <MetricCard label="Sharpe" value={metrics?.sharpe ?? null} accent="good" />
        <MetricCard label="Max DD" value={metrics?.max_drawdown ?? null} accent="bad" />
        <MetricCard label="Beta" value={metrics?.beta ?? null} accent="neutral" />
      </div>

      <div className="grid grid-cols-5 gap-2">
        <HistoryChart data={toSeries("var_95")} dataKey="VaR 95" color="#ef5350" />
        <HistoryChart data={toSeries("var_99")} dataKey="VaR 99" color="#ef5350" />
        <HistoryChart data={toSeries("sharpe")} dataKey="Sharpe" color="#26a69a" />
        <HistoryChart data={toSeries("max_drawdown")} dataKey="Max DD" color="#ef5350" />
        <HistoryChart data={toSeries("beta")} dataKey="Beta" color="#58a6ff" />
      </div>
    </div>
  );
}
