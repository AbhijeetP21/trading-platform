import { recordLatency } from "./latency";

/** Build a fully-qualified WebSocket URL.
 *  In dev, vite proxies /ws → ws://localhost:8000/ws so the relative
 *  path works. VITE_WS_URL overrides when the frontend is served
 *  separately (e.g. behind nginx without proxying).
 */
function url(path: string): string {
  const base = import.meta.env.VITE_WS_URL || "";
  if (base) return base + path;
  // Browser-relative: same origin, swap http(s)→ws(s).
  const loc = window.location;
  const proto = loc.protocol === "https:" ? "wss:" : "ws:";
  return `${proto}//${loc.host}${path}`;
}

interface Handle {
  close: () => void;
}

/** Open a managed WebSocket with exponential-backoff auto-reconnect.
 *  The `onMessage` callback receives the parsed JSON payload; if it
 *  contains a `server_ts` field, the latency tracker is fed
 *  automatically.
 */
export function openWS<T = unknown>(
  path: string,
  onMessage: (data: T) => void,
): Handle {
  let closed = false;
  let ws: WebSocket | null = null;
  let retry = 0;

  const connect = () => {
    if (closed) return;
    ws = new WebSocket(url(path));

    ws.onopen = () => {
      retry = 0;
    };

    ws.onmessage = (ev) => {
      try {
        const data = JSON.parse(ev.data);
        if (data && typeof data.server_ts === "number") {
          recordLatency(data.server_ts);
        }
        onMessage(data as T);
      } catch {
        /* ignore malformed payloads */
      }
    };

    ws.onclose = () => {
      if (closed) return;
      // Exponential backoff capped at 30s.
      const delay = Math.min(30_000, 500 * 2 ** retry);
      retry++;
      setTimeout(connect, delay);
    };

    ws.onerror = () => ws?.close();
  };

  connect();

  return {
    close: () => {
      closed = true;
      ws?.close();
    },
  };
}
