interface Props {
  symbol: string;
}

/** Placeholder — real lightweight-charts implementation lands in commit 15. */
export default function Chart({ symbol }: Props) {
  return (
    <div className="bg-bg flex flex-col items-center justify-center text-muted">
      <div className="text-4xl font-mono">{symbol}</div>
      <div className="text-xs mt-2">Chart placeholder</div>
    </div>
  );
}
