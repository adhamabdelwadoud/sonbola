/** Brand tokens: coral #F0583C (logo bread & wheat), charcoal #36383A (wordmark), warm surface #FFF6F3 */
const v = (n) => `rgb(var(--${n}) / <alpha-value>)`
export default {
  content: ['./index.html', './src/**/*.{js,jsx}'],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        coral: { 50: '#FFF6F3', 100: '#FFE8E1', 200: '#FFD0C4', 300: '#FBA999', 400: '#F6806A', DEFAULT: '#F0583C', 500: '#F0583C', 600: '#D6432A', 700: '#B03520', 800: '#8A2A19' },
        charcoal: { DEFAULT: '#36383A', 900: '#1F2021', 800: '#2A2C2D', 700: '#36383A', 600: '#4A4D4F', 500: '#6B6E70', 400: '#8E9193', 300: '#B8BABC', 200: '#E3E4E5', 100: '#F1F1F2' },
        bg: v('bg'), surface: v('surface'), card: v('card'), ink: v('ink'), muted: v('muted'), line: v('line'),
      },
      fontFamily: { sans: ['"IBM Plex Sans Arabic"', 'Cairo', 'system-ui', 'sans-serif'] },
      borderRadius: { xl: '12px', '2xl': '16px' },
    },
  },
  plugins: [],
}
