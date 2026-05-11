/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // Trading-terminal palette. Background gradient mirrors GitHub
        // dark; up/down match the convention used by TradingView and
        // most retail brokers.
        bg: "#0d1117",
        panel: "#161b22",
        border: "#30363d",
        accent: "#58a6ff",
        up: "#26a69a",
        down: "#ef5350",
        muted: "#8b949e",
        text: "#c9d1d9",
      },
      fontFamily: {
        mono: ["ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
    },
  },
  plugins: [],
};
