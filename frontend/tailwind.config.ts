import type { Config } from "tailwindcss";

// Palette: an examiner's desk. Cool grey desk, white answer sheets, navy ink,
// red marking pen, green ticks, yellow highlighter.
const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        desk: "#EEF1F5",
        sheet: "#FFFFFF",
        ink: "#17243A",
        muted: "#5B6B80",
        graph: "#D3DCE7",
        pen: "#C42B2B",
        tick: "#1D7A59",
        hi: "#FBE38A",
        amber: "#A66A00",
      },
      fontFamily: {
        serif: ['"Newsreader"', "Georgia", "serif"],
        sans: ['"Instrument Sans"', "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
export default config;
