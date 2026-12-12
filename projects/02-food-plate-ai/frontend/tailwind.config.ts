import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        ink: "#071426",
        panel: "#102238",
        lime: "#B7F34A",
        mint: "#DFFFA7",
      },
      boxShadow: {
        glow: "0 0 60px rgba(183, 243, 74, 0.12)",
      },
    },
  },
  plugins: [],
};
export default config;
