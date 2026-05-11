import { useEffect } from "react";

import { openWS } from "@/api/ws";
import { useTickStore } from "@/store/tickStore";
import type { TickResponse } from "@/types";

/** Subscribe to /ws/ticks/{symbol} for each symbol; writes into tickStore.
 *  Tearing down by re-running effect when `symbols` reference changes.
 */
export function useTickStream(symbols: string[]): void {
  const setQuote = useTickStore((s) => s.setQuote);

  useEffect(() => {
    const handles = symbols.map((sym) =>
      openWS<TickResponse>(`/ws/ticks/${sym}`, (tick) => {
        setQuote(tick);
      }),
    );
    return () => handles.forEach((h) => h.close());
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [symbols.join(",")]);
}
