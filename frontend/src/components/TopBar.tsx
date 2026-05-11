import { useEffect, useState } from "react";

import { getAvgLatency } from "@/api/latency";

/** NYSE regular trading hours in ET: 09:30 – 16:00 weekdays. */
function marketStatus(now: Date): "open" | "pre" | "post" | "closed" {
  const fmt = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/New_York",
    hour: "numeric",
    minute: "numeric",
    weekday: "short",
    hour12: false,
  });
  const parts = fmt.formatToParts(now);
  const get = (t: string) =>
    parts.find((p) => p.type === t)?.value ?? "";
  const weekday = get("weekday");
  const hm = parseInt(get("hour"), 10) * 60 + parseInt(get("minute"), 10);
  if (weekday === "Sat" || weekday === "Sun") return "closed";
  if (hm < 4 * 60) return "closed";
  if (hm < 9 * 60 + 30) return "pre";
  if (hm < 16 * 60) return "open";
  if (hm < 20 * 60) return "post";
  return "closed";
}

export default function TopBar() {
  const [now, setNow] = useState(new Date());
  const [latency, setLatency] = useState<number | null>(null);

  // Single low-frequency timer drives both the clock and the latency
  // readout — decoupling render rate from message rate keeps React
  // out of the hot path.
  useEffect(() => {
    const t = setInterval(() => {
      setNow(new Date());
      setLatency(getAvgLatency());
    }, 250);
    return () => clearInterval(t);
  }, []);

  const status = marketStatus(now);
  const statusColor = {
    open: "text-up",
    pre: "text-yellow-400",
    post: "text-yellow-400",
    closed: "text-muted",
  }[status];

  // Visual cue for latency budget; <100ms is the spec target.
  const latColor =
    latency === null
      ? "text-muted"
      : latency < 100
      ? "text-up"
      : latency < 250
      ? "text-yellow-400"
      : "text-down";

  return (
    <header className="flex items-center justify-between px-4 bg-panel text-sm">
      <div className="flex items-center gap-3">
        <span className="font-semibold tracking-wide text-accent">
          TRADING ANALYTICS
        </span>
        <span className={"text-xs uppercase " + statusColor}>
          ● {status}
        </span>
      </div>
      <div className="flex items-center gap-4 text-xs font-mono">
        <span className="text-muted">
          latency{" "}
          <span className={latColor}>
            {latency === null ? "—" : Math.round(latency)}
          </span>
          {" "}ms
        </span>
        <span className="text-muted">{now.toUTCString().slice(17, 25)} UTC</span>
      </div>
    </header>
  );
}
