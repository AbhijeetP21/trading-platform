import { useEffect, useState } from "react";
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip } from "recharts";

import { getPortfolioPnL, listPortfolios } from "@/api/rest";
import { openWS } from "@/api/ws";
import type { Portfolio, PortfolioPnL } from "@/types";

const SLICE_COLORS = [
  "#58a6ff", "#26a69a", "#ef5350", "#f0b429",
  "#a371f7", "#8b949e", "#56d364", "#db61a2",
];

function fmt(n: number | null | undefined, digits = 2): string {
  if (n === null || n === undefined || Number.isNaN(n)) return "—";
  return n.toLocaleString(undefined, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

function PnLBadge({ value }: { value: number | null }) {
  if (value === null) return <span className="text-muted">—</span>;
  const cls = value > 0 ? "text-up" : value < 0 ? "text-down" : "text-muted";
  const sign = value > 0 ? "+" : "";
  return <span className={cls + " font-mono"}>{sign}{fmt(value)}</span>;
}

export default function PortfolioPanel() {
  const [portfolios, setPortfolios] = useState<Portfolio[]>([]);
  const [selected, setSelected] = useState<number | null>(null);
  const [pnl, setPnL] = useState<PortfolioPnL | null>(null);

  useEffect(() => {
    listPortfolios().then((ps) => {
      setPortfolios(ps);
      if (ps.length > 0) setSelected(ps[0].id);
    });
  }, []);

  useEffect(() => {
    if (selected === null) return;
    let cancelled = false;
    // Seed via REST so the table renders immediately; WS then streams
    // updates on every tick of any held symbol.
    getPortfolioPnL(selected).then((p) => !cancelled && setPnL(p));
    const handle = openWS<PortfolioPnL>(
      `/ws/portfolio/${selected}`,
      (p) => !cancelled && setPnL(p),
    );
    return () => {
      cancelled = true;
      handle.close();
    };
  }, [selected]);

  if (portfolios.length === 0) {
    return (
      <div className="p-4 text-sm text-muted">
        No portfolios yet. Run <code className="text-accent">seed.py</code> to
        load the demo portfolio.
      </div>
    );
  }

  const pieData = pnl
    ? Object.entries(pnl.by_symbol).map(([sym, mv]) => ({ name: sym, value: mv }))
    : [];

  return (
    <div className="flex h-full">
      <div className="flex-1 overflow-auto p-4">
        <div className="flex items-center gap-3 mb-3">
          <select
            value={selected ?? ""}
            onChange={(e) => setSelected(Number(e.target.value))}
            className="bg-panel border border-border rounded px-2 py-1 text-sm"
          >
            {portfolios.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>
          {pnl && (
            <div className="flex gap-6 text-sm">
              <div>
                <span className="text-muted text-xs">Market Value </span>
                <span className="font-mono">${fmt(pnl.total_market_value)}</span>
              </div>
              <div>
                <span className="text-muted text-xs">Unrealized P&L </span>
                <PnLBadge value={pnl.total_unrealized_pnl} />
                <span className="text-muted text-xs ml-1">
                  ({fmt(pnl.total_unrealized_pnl_pct)}%)
                </span>
              </div>
            </div>
          )}
        </div>

        {pnl && (
          <table className="w-full text-sm font-mono">
            <thead className="text-muted text-xs">
              <tr className="border-b border-border">
                <th className="text-left py-1">Symbol</th>
                <th className="text-right">Qty</th>
                <th className="text-right">Avg Cost</th>
                <th className="text-right">Price</th>
                <th className="text-right">Market Val</th>
                <th className="text-right">Unrealized $</th>
                <th className="text-right">Unrealized %</th>
              </tr>
            </thead>
            <tbody>
              {pnl.positions.map((p) => (
                <tr key={p.symbol} className="border-b border-border/40">
                  <td className="py-1">{p.symbol}</td>
                  <td className="text-right">{fmt(p.quantity, 4)}</td>
                  <td className="text-right">{fmt(p.avg_cost)}</td>
                  <td className="text-right">{fmt(p.current_price)}</td>
                  <td className="text-right">{fmt(p.market_value)}</td>
                  <td className="text-right"><PnLBadge value={p.unrealized_pnl} /></td>
                  <td className="text-right"><PnLBadge value={p.unrealized_pnl_pct} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      <div className="w-64 border-l border-border p-3">
        <div className="text-xs uppercase text-muted tracking-wider mb-2">
          Allocation
        </div>
        {pieData.length > 0 && (
          <ResponsiveContainer width="100%" height={200}>
            <PieChart>
              <Pie
                data={pieData}
                dataKey="value"
                nameKey="name"
                outerRadius={75}
                innerRadius={40}
                label={(d) => d.name}
                labelLine={false}
              >
                {pieData.map((_, i) => (
                  <Cell key={i} fill={SLICE_COLORS[i % SLICE_COLORS.length]} />
                ))}
              </Pie>
              <Tooltip
                contentStyle={{
                  background: "#161b22",
                  border: "1px solid #30363d",
                }}
              />
            </PieChart>
          </ResponsiveContainer>
        )}
      </div>
    </div>
  );
}
