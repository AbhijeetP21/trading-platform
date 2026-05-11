import { useEffect, useRef, useState } from "react";
import {
  createChart,
  type IChartApi,
  type ISeriesApi,
  type UTCTimestamp,
} from "lightweight-charts";

import { getHistory, type Interval } from "@/api/rest";

interface Props {
  symbol: string;
}

const INTERVALS: Interval[] = ["1m", "5m", "1h", "1d"];

/** Candlestick + volume chart driven by REST history.
 *  Live append happens in commit 16 (WS).
 */
export default function Chart({ symbol }: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candleRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const volumeRef = useRef<ISeriesApi<"Histogram"> | null>(null);
  const [interval, setInterval] = useState<Interval>("1m");

  // Create chart once; resize on container changes.
  useEffect(() => {
    if (!containerRef.current) return;
    const chart = createChart(containerRef.current, {
      layout: { background: { color: "#0d1117" }, textColor: "#c9d1d9" },
      grid: {
        vertLines: { color: "#21262d" },
        horzLines: { color: "#21262d" },
      },
      timeScale: { timeVisible: true, secondsVisible: false },
      rightPriceScale: { borderColor: "#30363d" },
      autoSize: true,
    });

    const candle = chart.addCandlestickSeries({
      upColor: "#26a69a",
      downColor: "#ef5350",
      borderUpColor: "#26a69a",
      borderDownColor: "#ef5350",
      wickUpColor: "#26a69a",
      wickDownColor: "#ef5350",
    });

    const volume = chart.addHistogramSeries({
      color: "#30363d",
      priceFormat: { type: "volume" },
      priceScaleId: "",
    });
    volume.priceScale().applyOptions({
      scaleMargins: { top: 0.75, bottom: 0 },
    });

    chartRef.current = chart;
    candleRef.current = candle;
    volumeRef.current = volume;

    return () => {
      chart.remove();
      chartRef.current = null;
    };
  }, []);

  // Reload data when symbol or interval changes.
  useEffect(() => {
    if (!candleRef.current || !volumeRef.current) return;
    let cancelled = false;
    getHistory(symbol, interval).then((bars) => {
      if (cancelled) return;
      const candles = bars.map((b) => ({
        time: Math.floor(b.ts) as UTCTimestamp,
        open: b.open,
        high: b.high,
        low: b.low,
        close: b.close,
      }));
      const vols = bars.map((b) => ({
        time: Math.floor(b.ts) as UTCTimestamp,
        value: b.volume,
        color: b.close >= b.open ? "rgba(38,166,154,0.5)" : "rgba(239,83,80,0.5)",
      }));
      candleRef.current!.setData(candles);
      volumeRef.current!.setData(vols);
      chartRef.current?.timeScale().fitContent();
    });
    return () => {
      cancelled = true;
    };
  }, [symbol, interval]);

  return (
    <div className="bg-bg flex flex-col min-w-0">
      <div className="flex items-center justify-between px-3 py-2 border-b border-border bg-panel">
        <div className="font-mono text-lg">{symbol}</div>
        <div className="flex gap-1">
          {INTERVALS.map((iv) => (
            <button
              key={iv}
              onClick={() => setInterval(iv)}
              className={
                "px-2 py-0.5 text-xs rounded " +
                (interval === iv
                  ? "bg-accent/20 text-accent"
                  : "text-muted hover:text-text")
              }
            >
              {iv}
            </button>
          ))}
        </div>
      </div>
      <div ref={containerRef} className="flex-1 min-h-0" />
    </div>
  );
}
