import { useEffect, useRef, useState } from "react";

/** Rolling-average latency display (last N samples) driven by an
 *  external callback. Components call `record(serverTs)` whenever a
 *  WS message arrives with a server_ts field.
 */
export function useLatency(window = 100): {
  ms: number | null;
  record: (serverTs: number) => void;
} {
  const samples = useRef<number[]>([]);
  const [ms, setMs] = useState<number | null>(null);

  const record = (serverTs: number) => {
    const lat = (Date.now() / 1000 - serverTs) * 1000;
    samples.current.push(lat);
    if (samples.current.length > window) samples.current.shift();
  };

  // Recompute the displayed average at 4Hz — decoupling render rate
  // from message rate keeps React out of the hot path.
  useEffect(() => {
    const t = setInterval(() => {
      const arr = samples.current;
      if (arr.length === 0) {
        setMs(null);
        return;
      }
      const avg = arr.reduce((a, b) => a + b, 0) / arr.length;
      setMs(Math.round(avg));
    }, 250);
    return () => clearInterval(t);
  }, []);

  return { ms, record };
}
