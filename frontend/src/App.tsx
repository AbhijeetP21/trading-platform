import { useState } from "react";

import TopBar from "@/components/TopBar";
import Watchlist from "@/components/Watchlist";
import Chart from "@/components/Chart";
import OrderBook from "@/components/OrderBook";
import PortfolioPanel from "@/components/PortfolioPanel";
import RiskPanel from "@/components/RiskPanel";
import AlertsPanel from "@/components/AlertsPanel";

type BottomTab = "portfolio" | "risk" | "alerts";

/**
 * 5-region grid:
 *   ┌─────────────────────────────────────────────┐
 *   │                  TopBar                     │
 *   ├──────────┬──────────────────────┬───────────┤
 *   │ Watchlist│        Chart         │ OrderBook │
 *   ├──────────┴──────────────────────┴───────────┤
 *   │   Portfolio | Risk | Alerts  (tabbed)        │
 *   └─────────────────────────────────────────────┘
 */
export default function App() {
  const [symbol, setSymbol] = useState<string>("AAPL");
  const [tab, setTab] = useState<BottomTab>("portfolio");

  return (
    <div className="h-full grid grid-rows-[44px_minmax(0,1fr)_280px] bg-bg text-text">
      <TopBar />

      <div className="grid grid-cols-[220px_minmax(0,1fr)_280px] min-h-0 border-y border-border">
        <Watchlist active={symbol} onSelect={setSymbol} />
        <Chart symbol={symbol} />
        <OrderBook symbol={symbol} />
      </div>

      <div className="flex flex-col min-h-0">
        <div className="flex gap-4 px-4 py-2 border-b border-border bg-panel text-sm">
          {(["portfolio", "risk", "alerts"] as const).map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              className={
                "px-3 py-1 rounded-md transition-colors " +
                (tab === t
                  ? "bg-accent/20 text-accent"
                  : "text-muted hover:text-text")
              }
            >
              {t[0].toUpperCase() + t.slice(1)}
            </button>
          ))}
        </div>
        <div className="flex-1 overflow-auto">
          {tab === "portfolio" && <PortfolioPanel />}
          {tab === "risk" && <RiskPanel />}
          {tab === "alerts" && <AlertsPanel />}
        </div>
      </div>
    </div>
  );
}
