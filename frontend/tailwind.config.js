/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        // Semantic theme tokens driven by design.md Light & Dark CSS custom properties
        'ql-bg': 'rgb(var(--ql-bg-rgb) / <alpha-value>)',
        'ql-surface': 'rgb(var(--ql-surface-rgb) / <alpha-value>)',
        'ql-surface-2': 'rgb(var(--ql-surface-2-rgb) / <alpha-value>)',
        'ql-border': 'rgb(var(--ql-border-rgb) / <alpha-value>)',
        'ql-border-2': 'rgb(var(--ql-border-2-rgb) / <alpha-value>)',
        'ql-text': 'rgb(var(--ql-text-rgb) / <alpha-value>)',
        'ql-text-muted': 'rgb(var(--ql-text-muted-rgb) / <alpha-value>)',
        'ql-accent': 'rgb(var(--ql-accent-rgb) / <alpha-value>)',
        'ql-accent-dark': 'rgb(var(--ql-accent-dark-rgb) / <alpha-value>)',
        'ql-green': 'rgb(var(--ql-green-rgb) / <alpha-value>)',
        'ql-red': 'rgb(var(--ql-red-rgb) / <alpha-value>)',
        'ql-yellow': 'rgb(var(--ql-yellow-rgb) / <alpha-value>)',
        'ql-blue': 'rgb(var(--ql-blue-rgb) / <alpha-value>)',
        'ql-purple': 'rgb(var(--ql-purple-rgb) / <alpha-value>)',
      },
      fontFamily: {
        sans: ['"IBM Plex Sans"', '"Helvetica Neue"', 'Arial', 'sans-serif'],
        mono: ['"IBM Plex Mono"', '"SFMono-Regular"', 'Consolas', 'monospace'],
      },
    },
  },
  plugins: [],
}
