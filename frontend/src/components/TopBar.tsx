import { useEffect, useState } from "react";

/** NYSE regular trading hours in ET: 09:30 – 16:00 weekdays. */
function marketStatus(now: Date): "open" | "pre" | "post" | "closed" {
  // Convert to America/New_York (DST-aware).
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
  const hour = parseInt(get("hour"), 10);
  const minute = parseInt(get("minute"), 10);
  const hm = hour * 60 + minute;
  if (weekday === "Sat" || weekday === "Sun") return "closed";
  if (hm < 4 * 60) return "closed";
  if (hm < 9 * 60 + 30) return "pre";
  if (hm < 16 * 60) return "open";
  if (hm < 20 * 60) return "post";
  return "closed";
}

export default function TopBar() {
  const [now, setNow] = useState(new Date());
  useEffect(() => {
    const t = setInterval(() => setNow(new Date()), 1000);
    return () => clearInterval(t);
  }, []);

  const status = marketStatus(now);
  const statusColor = {
    open: "text-up",
    pre: "text-yellow-400",
    post: "text-yellow-400",
    closed: "text-muted",
  }[status];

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
          latency&nbsp;
          <span className="text-text" id="lat-indicator">
            —
          </span>
          &nbsp;ms
        </span>
        <span className="text-muted">{now.toUTCString().slice(17, 25)} UTC</span>
      </div>
    </header>
  );
}
