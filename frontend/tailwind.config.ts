import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        // One brand colour. Everything else is neutral graphite or white.
        brand: {
          50: "#eef6f4",
          100: "#d4ebe6",
          500: "#1f7a6d",
          600: "#176358",
          700: "#124e46",
        },
        graphite: {
          50: "#f6f7f8",
          100: "#eceef0",
          200: "#d7dbdf",
          400: "#8a929b",
          600: "#4b535c",
          800: "#23282e",
          900: "#15181c",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "Segoe UI", "Roboto", "sans-serif"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(21,24,28,0.04), 0 1px 1px rgba(21,24,28,0.03)",
      },
    },
  },
  plugins: [],
};

export default config;
