import { useEffect } from "react";
import toast from "react-hot-toast";

import { openWS } from "@/api/ws";
import type { AlertFiredEvent } from "@/types";

/** Subscribes to /ws/alerts and pops a toast for each fired alert. */
export function useAlertStream(): void {
  useEffect(() => {
    const h = openWS<AlertFiredEvent>("/ws/alerts", (ev) => {
      toast(
        `${ev.symbol} ${ev.condition_type.replace("_", " ")} — px ${ev.triggered_price.toFixed(2)}`,
        { icon: "🔔" },
      );
    });
    return () => h.close();
  }, []);
}
