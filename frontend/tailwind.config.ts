import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        paper: "#FAF8F5",
        surface: "#FFFFFF",
        subtle: "#F3EFE8",
        ink: "#1F1F1F",
        muted: "#57534E",
        border: "#E4DFD5",
        accent: {
          DEFAULT: "#0F766E",
          hover: "#0D645D",
          soft: "#EEF6F5",
          border: "#B7DAD6",
        },
      },
      fontFamily: {
        sans: ["var(--font-sans)", "system-ui", "sans-serif"],
        serif: ["var(--font-serif)", "Georgia", "serif"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(31, 31, 31, 0.05)",
      },
    },
  },
  plugins: [],
};

export default config;
