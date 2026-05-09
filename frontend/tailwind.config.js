/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      colors: {
        fraud: {
          50: "#fff1f1",
          100: "#ffe1e1",
          200: "#ffc7c7",
          300: "#ff9f9f",
          400: "#ff6b6b",
          500: "#ff3d3d",
          600: "#e70000",
          700: "#c00000",
          800: "#9f0000",
          900: "#840000",
        },
      },
    },
  },
  plugins: [],
};
