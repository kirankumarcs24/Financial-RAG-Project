import path from 'path';
import { fileURLToPath } from 'url';

const __dirname = path.dirname(fileURLToPath(import.meta.url)).replace(/\\/g, '/');

/** @type {import('tailwindcss').Config} */
export default {
  content: [
    `${__dirname}/index.html`,
    `${__dirname}/src/**/*.{js,ts,jsx,tsx}`,
    './index.html',
    './src/**/*.{js,ts,jsx,tsx}',
  ],
  theme: {
    extend: {
      colors: {
        // Core Deep Black & Subtle Charcoal Surfaces
        obsidian: {
          DEFAULT: '#080808',
          soft: '#0B0B0B',
        },
        charcoal: {
          DEFAULT: '#111111',
          elevated: '#171717',
          hover: '#1D1D1D',
          line: '#242424',
          ink: '#414141',
        },
        // Refined Monochrome Greys (contrast-calibrated for #080808)
        sage: {
          ink: '#E2E2E2',      // Primary legible headline/emphasis on #080808
          body: '#C6C6C6',     // Comfortable long-form reading text
          support: '#A0A0A0',  // Supporting text (#A0A0A0)
          dim: '#858585',      // Secondary text (#858585)
          muted: '#5E5E5E',    // Ultra-muted metadata
        },
        // Restrained Olive Accents (used sparingly for interactive cues)
        olive: {
          DEFAULT: '#858D54',
          light: '#9BA36B',
          bright: '#B2BA84',
          muted: '#656C40',
          border: '#2B2E24',
          wash: '#151711',
        },
        // Muted Warning Palette for Withdrawn Regulations
        warning: {
          bg: '#1A1311',
          border: '#57362B',
          text: '#D89B86',
          muted: '#A87361',
        },
      },
      fontFamily: {
        serif: ['Newsreader', 'Georgia', 'Cambria', 'serif'],
        sans: ['Inter', 'system-ui', 'sans-serif'],
        mono: ['JetBrains Mono', 'Menlo', 'Courier New', 'monospace'],
      },
      boxShadow: {
        panel: '0 10px 32px rgba(0, 0, 0, 0.5)',
        card: '0 2px 14px rgba(0, 0, 0, 0.4)',
        subtle: '0 1px 0 rgba(255, 255, 255, 0.04)',
      },
      letterSpacing: {
        masthead: '0.18em',
        editorial: '0.06em',
      },
    },
  },
  plugins: [],
};
