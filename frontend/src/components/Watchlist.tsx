interface Props {
  active: string;
  onSelect: (symbol: string) => void;
}

const PLACEHOLDER_TICKERS = [
  "AAPL", "MSFT", "GOOGL", "AMZN", "NVDA",
  "META", "TSLA", "JPM", "GS", "SPY",
];

/** Static watchlist — replaced by REST + WS streams in commit 15/16. */
export default function Watchlist({ active, onSelect }: Props) {
  return (
    <div className="bg-panel border-r border-border overflow-y-auto">
      <div className="px-3 py-2 text-xs uppercase text-muted tracking-wider border-b border-border">
        Watchlist
      </div>
      {PLACEHOLDER_TICKERS.map((sym) => (
        <button
          key={sym}
          onClick={() => onSelect(sym)}
          className={
            "w-full flex items-center justify-between px-3 py-2 text-sm border-b border-border/40 transition-colors " +
            (active === sym ? "bg-accent/10 text-accent" : "hover:bg-bg")
          }
        >
          <span className="font-mono">{sym}</span>
          <span className="text-muted text-xs font-mono">—</span>
        </button>
      ))}
    </div>
  );
}
