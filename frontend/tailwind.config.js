/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          50: '#f0f4f8',
          100: '#d9e2ec',
          200: '#bcccdc',
          300: '#9fb3c8',
          400: '#627d98',
          500: '#334e68',
          600: '#243b53',
          700: '#1a2f4a',
          800: '#102a43',
          900: '#0b1f33',
          950: '#071525',
        },
        brand: {
          blue: '#2563eb',
          soft: '#eff6ff',
          purple: '#6d28d9',
          purpleSoft: '#f5f3ff',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Roboto', 'sans-serif'],
      },
      boxShadow: {
        card: '0 1px 3px 0 rgba(11, 31, 51, 0.05), 0 1px 2px -1px rgba(11, 31, 51, 0.04)',
        'card-hover': '0 10px 25px -5px rgba(11, 31, 51, 0.08), 0 4px 10px -6px rgba(11, 31, 51, 0.04)',
        soft: '0 4px 20px -2px rgba(11, 31, 51, 0.06)',
      },
    },
  },
  plugins: [],
};
