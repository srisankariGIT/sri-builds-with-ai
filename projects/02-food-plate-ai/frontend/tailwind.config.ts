import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{js,ts,jsx,tsx,mdx}"],
  theme: {
    extend: {
      colors: {
        ink: "#254222",
        panel: "#CAE4C5",
        lime: "#99CC66",
        mint: "#ECE2B1",
      },
      boxShadow: {
        glow: "0 0 48px rgba(153, 204, 102, 0.22)",
      },
    },
  },
  plugins: [],
};
export default config;
