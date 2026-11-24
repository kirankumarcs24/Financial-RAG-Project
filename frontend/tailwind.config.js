/** @type {import('tailwindcss').Config} */
export default {
  content: [
    './index.html',
    './src/**/*.{js,ts,jsx,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        navy: {
          DEFAULT: '#0f1f3d',
          light: '#1a3260',
          lighter: '#243b6e',
          50: '#f0f4ff',
          100: '#d6e0ff',
        },
        ivory: {
          DEFAULT: '#f5f0e8',
          dark: '#ede6d6',
          darker: '#e0d5c0',
        },
        gold: {
          DEFAULT: '#b8963e',
          light: '#d4af5a',
          muted: '#8a6f2e',
          pale: '#fdf6e3',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        serif: ['Georgia', 'Cambria', 'serif'],
      },
      boxShadow: {
        card: '0 1px 3px rgba(15,31,61,0.07), 0 1px 2px rgba(15,31,61,0.05)',
        'card-hover': '0 4px 16px rgba(15,31,61,0.11), 0 2px 4px rgba(15,31,61,0.07)',
        panel: '0 2px 10px rgba(15,31,61,0.09)',
        inset: 'inset 0 1px 3px rgba(15,31,61,0.08)',
      },
      typography: {
        DEFAULT: {
          css: {
            color: '#2d3748',
            lineHeight: '1.75',
          },
        },
      },
    },
  },
  plugins: [],
}
