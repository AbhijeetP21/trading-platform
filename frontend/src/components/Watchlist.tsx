import { useEffect, useState } from "react";

import { listTickers } from "@/api/rest";
import { useTickStore } from "@/store/tickStore";
import type { TickerInfo } from "@/types";

interface Props {
  active: string;
  onSelect: (symbol: string) => void;
}

function Sparkline({ values }: { values: number[] }) {
  if (values.length < 2) {
    return <span className="text-muted text-xs">—</span>;
  }
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;
  const w = 60;
  const h = 18;
  const pts = values
    .map((v, i) => {
      const x = (i / (values.length - 1)) * w;
      const y = h - ((v - min) / range) * h;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  const up = values[values.length - 1] >= values[0];
  return (
    <svg width={w} height={h} className="overflow-visible">
      <polyline
        fill="none"
        stroke={up ? "#26a69a" : "#ef5350"}
        strokeWidth="1.5"
        points={pts}
      />
    </svg>
  );
}

export default function Watchlist({ active, onSelect }: Props) {
  const [tickers, setTickers] = useState<TickerInfo[]>([]);
  const quotes = useTickStore((s) => s.quotes);
  const sparks = useTickStore((s) => s.sparklines);

  useEffect(() => {
    listTickers().then(setTickers).catch(() => {
      /* swallowed — TopBar will show backend unhealthy via /health */
    });
  }, []);

  return (
    <div className="bg-panel border-r border-border overflow-y-auto">
      <div className="px-3 py-2 text-xs uppercase text-muted tracking-wider border-b border-border">
        Watchlist
      </div>
      {tickers.map((t) => {
        const live = quotes[t.symbol] ?? t.latest_quote;
        const price = live?.close;
        // % change vs first sparkline sample — visible-since-load.
        const spark = sparks[t.symbol] ?? [];
        const pct =
          spark.length >= 2
            ? ((spark[spark.length - 1] - spark[0]) / spark[0]) * 100
            : 0;
        const pctColor = pct === 0 ? "text-muted" : pct > 0 ? "text-up" : "text-down";

        return (
          <button
            key={t.symbol}
            onClick={() => onSelect(t.symbol)}
            className={
              "w-full grid grid-cols-[1fr_auto] gap-x-2 px-3 py-2 text-sm border-b border-border/40 transition-colors text-left " +
              (active === t.symbol
                ? "bg-accent/10 text-accent"
                : "hover:bg-bg")
            }
          >
            <div>
              <div className="font-mono">{t.symbol}</div>
              <div className="text-[10px] text-muted">{t.sector}</div>
            </div>
            <div className="flex flex-col items-end">
              <div className="font-mono text-xs">
                {price !== undefined ? price.toFixed(2) : "—"}
              </div>
              <div className={"text-[10px] font-mono " + pctColor}>
                {spark.length >= 2 ? `${pct >= 0 ? "+" : ""}${pct.toFixed(2)}%` : "—"}
              </div>
            </div>
            <div className="col-span-2 mt-1">
              <Sparkline values={spark} />
            </div>
          </button>
        );
      })}
    </div>
  );
}
