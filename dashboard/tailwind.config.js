/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        ink: {
          950: '#080B0A',
          900: '#0D1210',
          800: '#111815',
          700: '#18221D',
        },
        navy: {
          950: '#080B0A',
          900: '#111815',
          800: '#18221D',
          700: '#223029',
        },
        silverglass: '#DCE4DF',
        'silver-mist': '#AAB6AF',
        'muted-steel': '#69766F',
        limeglass: {
          DEFAULT: '#C7F36B',
          glow: '#D9FF89',
        },
      },
      fontFamily: {
        display: ['"Space Grotesk"', '"Inter"', 'system-ui', 'sans-serif'],
        sans: ['"Inter"', 'ui-sans-serif', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      boxShadow: {
        glass: '0 14px 40px -18px rgba(0, 0, 0, 0.85), inset 0 1px 0 rgba(220, 228, 223, 0.1)',
        'lime-soft': '0 0 0 1px rgba(199, 243, 107, 0.32), 0 12px 32px -16px rgba(199, 243, 107, 0.22)',
      },
    },
  },
  plugins: [],
};
