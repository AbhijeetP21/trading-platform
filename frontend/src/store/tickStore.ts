import { create } from "zustand";

import type { TickResponse } from "@/types";

/** Per-symbol slice of live quote state.
 *
 *  Using Zustand selectors with subscriber granularity (consumers
 *  pick out just `quotes[sym]`) avoids re-rendering the entire
 *  watchlist on every tick of an unrelated symbol.
 */
interface TickState {
  quotes: Record<string, TickResponse | null>;
  // Last N closes for sparklines — kept short to bound memory.
  sparklines: Record<string, number[]>;
  setQuote: (tick: TickResponse) => void;
}

const SPARKLINE_LEN = 30;

export const useTickStore = create<TickState>((set) => ({
  quotes: {},
  sparklines: {},
  setQuote: (tick) =>
    set((state) => {
      const prev = state.sparklines[tick.symbol] ?? [];
      const nextSpark = [...prev, tick.close].slice(-SPARKLINE_LEN);
      return {
        quotes: { ...state.quotes, [tick.symbol]: tick },
        sparklines: { ...state.sparklines, [tick.symbol]: nextSpark },
      };
    }),
}));
