import { type FormEvent, useEffect, useState } from "react";

import { createAlert, deleteAlert, listAlerts } from "@/api/rest";
import type { Alert, AlertCondition } from "@/types";

const TICKERS = ["AAPL", "MSFT", "GOOGL", "AMZN", "NVDA", "META", "TSLA", "JPM", "GS", "SPY"];
const CONDITIONS: { value: AlertCondition; label: string }[] = [
  { value: "price_above", label: "Price above" },
  { value: "price_below", label: "Price below" },
  { value: "percent_change", label: "% change in window" },
  { value: "volume_spike", label: "Volume spike (× baseline)" },
];

export default function AlertsPanel() {
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [symbol, setSymbol] = useState("AAPL");
  const [cond, setCond] = useState<AlertCondition>("price_above");
  const [threshold, setThreshold] = useState("100");
  const [window, setWindow] = useState("60");

  const refresh = () => listAlerts(false).then(setAlerts);
  useEffect(() => {
    refresh();
  }, []);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    const payload: Parameters<typeof createAlert>[0] = {
      symbol,
      condition_type: cond,
      threshold: Number(threshold),
    };
    if (cond === "percent_change" || cond === "volume_spike") {
      payload.window_seconds = Number(window);
    }
    await createAlert(payload);
    refresh();
  };

  const remove = async (id: number) => {
    await deleteAlert(id);
    refresh();
  };

  const active = alerts.filter((a) => a.is_active);
  const fired = alerts.filter((a) => !a.is_active);

  return (
    <div className="flex h-full">
      <form
        onSubmit={submit}
        className="w-72 border-r border-border p-3 flex flex-col gap-2 text-sm"
      >
        <div className="text-xs uppercase text-muted tracking-wider mb-1">
          New Alert
        </div>
        <label className="flex flex-col gap-1">
          <span className="text-xs text-muted">Symbol</span>
          <select
            value={symbol}
            onChange={(e) => setSymbol(e.target.value)}
            className="bg-bg border border-border rounded px-2 py-1"
          >
            {TICKERS.map((t) => <option key={t}>{t}</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-xs text-muted">Condition</span>
          <select
            value={cond}
            onChange={(e) => setCond(e.target.value as AlertCondition)}
            className="bg-bg border border-border rounded px-2 py-1"
          >
            {CONDITIONS.map((c) => (
              <option key={c.value} value={c.value}>{c.label}</option>
            ))}
          </select>
        </label>
        <label className="flex flex-col gap-1">
          <span className="text-xs text-muted">Threshold</span>
          <input
            type="number"
            step="0.01"
            value={threshold}
            onChange={(e) => setThreshold(e.target.value)}
            className="bg-bg border border-border rounded px-2 py-1 font-mono"
          />
        </label>
        {(cond === "percent_change" || cond === "volume_spike") && (
          <label className="flex flex-col gap-1">
            <span className="text-xs text-muted">Window (seconds)</span>
            <input
              type="number"
              value={window}
              onChange={(e) => setWindow(e.target.value)}
              className="bg-bg border border-border rounded px-2 py-1 font-mono"
            />
          </label>
        )}
        <button
          type="submit"
          className="mt-2 bg-accent/20 text-accent border border-accent/40 rounded px-3 py-1 hover:bg-accent/30"
        >
          Create alert
        </button>
      </form>

      <div className="flex-1 grid grid-cols-2 divide-x divide-border min-h-0">
        <AlertList title="Active" rows={active} onDelete={remove} />
        <AlertList title="Triggered" rows={fired} onDelete={remove} />
      </div>
    </div>
  );
}

function AlertList({
  title, rows, onDelete,
}: {
  title: string;
  rows: Alert[];
  onDelete: (id: number) => void;
}) {
  return (
    <div className="overflow-y-auto">
      <div className="px-3 py-2 text-xs uppercase text-muted tracking-wider border-b border-border bg-panel sticky top-0">
        {title} ({rows.length})
      </div>
      {rows.length === 0 && (
        <div className="p-3 text-xs text-muted">No alerts.</div>
      )}
      {rows.map((a) => (
        <div
          key={a.id}
          className="px-3 py-2 text-sm border-b border-border/40 flex justify-between items-start gap-3"
        >
          <div className="font-mono">
            <div>
              <span className="text-accent">{a.symbol}</span>{" "}
              {a.condition_type.replace("_", " ")}{" "}
              <span className="text-text">{a.threshold}</span>
              {a.window_seconds && (
                <span className="text-muted text-xs ml-1">
                  / {a.window_seconds}s
                </span>
              )}
            </div>
            {a.triggered_at && (
              <div className="text-[10px] text-muted">
                fired {new Date(a.triggered_at).toLocaleTimeString()}
              </div>
            )}
          </div>
          <button
            onClick={() => onDelete(a.id)}
            className="text-xs text-muted hover:text-down"
          >
            ×
          </button>
        </div>
      ))}
    </div>
  );
}
