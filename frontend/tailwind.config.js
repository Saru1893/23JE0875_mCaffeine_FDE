/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        brand: {
          50: '#eef4ff', 100: '#dfe9ff', 500: '#2f5fd0', 600: '#2548ab', 700: '#1e3a8a',
        },
      },
    },
  },
  plugins: [],
}
