/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        brand: { DEFAULT: "#F97316", light: "#FB923C", deep: "#EA580C" },
      },
    },
  },
  plugins: [],
};
