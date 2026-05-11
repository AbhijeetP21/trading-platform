export default function RiskPanel() {
  return (
    <div className="p-4 text-sm text-muted">
      Risk metrics — VaR 95 / VaR 99 / Sharpe / Max DD / Beta — populate
      once the 60-second scheduler runs its first pass.
    </div>
  );
}
