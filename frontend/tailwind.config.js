/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        'node-primary': '#6C3CE1',
        'node-secondary': '#8B5CF6',
        'node-accent': '#A78BFA',
        'node-dark': '#1E1B2E',
        'node-surface': '#2D2A3E',
        'node-text': '#E8E6F0',
      },
      fontFamily: {
        sans: ['Poppins', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
}
