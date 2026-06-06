/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#ffffff",
        bgsoft: "#f7f6f3",
        ink: "#1a1815",
        muted: "#6b6862",
        line: "#e5e3dd",
      },
    },
  },
  plugins: [],
};
