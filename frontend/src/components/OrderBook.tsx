interface Props {
  symbol: string;
}

export default function OrderBook({ symbol: _symbol }: Props) {
  return (
    <div className="bg-panel border-l border-border p-3 overflow-y-auto">
      <div className="text-xs uppercase text-muted tracking-wider mb-2">
        Order Book
      </div>
      <div className="text-muted text-xs">Awaiting feed…</div>
    </div>
  );
}
