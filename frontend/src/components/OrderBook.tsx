import { useEffect, useState } from "react";

import { getOrderBook } from "@/api/rest";
import type { OrderBook as OB, OrderBookLevel } from "@/types";

interface Props {
  symbol: string;
}

function maxSize(book: OB): number {
  const all = [...book.bids, ...book.asks].map((l) => l.size);
  return Math.max(1, ...all);
}

function Row({
  level, max, side,
}: {
  level: OrderBookLevel;
  max: number;
  side: "bid" | "ask";
}) {
  const widthPct = (level.size / max) * 100;
  const barColor = side === "bid" ? "bg-up/15" : "bg-down/15";
  const textColor = side === "bid" ? "text-up" : "text-down";
  return (
    <div className="relative grid grid-cols-2 text-xs font-mono px-2 py-0.5">
      <div
        className={"absolute inset-y-0 right-0 " + barColor}
        style={{
          width: `${widthPct}%`,
          ...(side === "bid" ? { right: 0 } : { left: 0, right: "auto" }),
        }}
      />
      <span className={"relative " + textColor}>{level.price.toFixed(2)}</span>
      <span className="relative text-right text-muted">{level.size}</span>
    </div>
  );
}

export default function OrderBook({ symbol }: Props) {
  const [book, setBook] = useState<OB | null>(null);
  const [err, setErr] = useState<string | null>(null);

  // Initial fetch. Live updates land in commit 16 (WS).
  useEffect(() => {
    let cancelled = false;
    setErr(null);
    setBook(null);
    const fetchIt = () =>
      getOrderBook(symbol)
        .then((b) => !cancelled && setBook(b))
        .catch(() => !cancelled && setErr("awaiting feed…"));
    fetchIt();
    // Poll every 500ms until WS lands.
    const t = setInterval(fetchIt, 500);
    return () => {
      cancelled = true;
      clearInterval(t);
    };
  }, [symbol]);

  if (!book) {
    return (
      <div className="bg-panel border-l border-border p-3">
        <div className="text-xs uppercase text-muted tracking-wider mb-2">
          Order Book
        </div>
        <div className="text-muted text-xs">{err ?? "loading…"}</div>
      </div>
    );
  }

  const max = maxSize(book);
  return (
    <div className="bg-panel border-l border-border overflow-hidden flex flex-col">
      <div className="px-3 py-2 text-xs uppercase text-muted tracking-wider border-b border-border">
        Order Book — {book.symbol}
      </div>
      <div className="flex-1 overflow-auto">
        {/* asks descending so best ask is closest to spread row */}
        {[...book.asks].reverse().map((lv, i) => (
          <Row key={`a-${i}`} level={lv} max={max} side="ask" />
        ))}
        <div className="text-center text-xs text-muted py-1 border-y border-border">
          spread{" "}
          {(book.asks[0].price - book.bids[0].price).toFixed(2)}
        </div>
        {book.bids.map((lv, i) => (
          <Row key={`b-${i}`} level={lv} max={max} side="bid" />
        ))}
      </div>
    </div>
  );
}
