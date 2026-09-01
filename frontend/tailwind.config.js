/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './app/**/*.{js,ts,jsx,tsx,mdx}',
    './components/**/*.{js,ts,jsx,tsx,mdx}',
    './lib/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        background: '#FFFFFF',
        foreground: '#0F172A',
        surface: {
          50: '#F8FAFC',
          100: '#F1F5F9',
          200: '#E2E8F0',
          300: '#CBD5E1',
          800: '#1E293B',
          900: '#0F172A',
          950: '#020617',
        },
        neon: {
          cyan: '#00F0FF',
          emerald: '#00FF88',
          purple: '#A855F7',
          amber: '#FFB800',
          rose: '#FF0055',
          blue: '#3B82F6',
        },
        primary: {
          50: '#F0FDF4',
          100: '#DCFCE7',
          500: '#10B981',
          600: '#059669',
          700: '#047857',
        },
      },
      animation: {
        'marquee': 'marquee 35s linear infinite',
        'marquee-reverse': 'marquee-reverse 35s linear infinite',
        'marquee-fast': 'marquee 20s linear infinite',
        'pulse-glow': 'pulse-glow 2.5s ease-in-out infinite',
        'neon-border': 'neon-border 4s linear infinite',
        'float': 'float 4s ease-in-out infinite',
      },
      keyframes: {
        marquee: {
          '0%': { transform: 'translateX(0%)' },
          '100%': { transform: 'translateX(-50%)' },
        },
        'marquee-reverse': {
          '0%': { transform: 'translateX(-50%)' },
          '100%': { transform: 'translateX(0%)' },
        },
        'pulse-glow': {
          '0%, 100%': {
            opacity: '1',
            filter: 'drop-shadow(0 0 12px rgba(0, 240, 255, 0.6))',
          },
          '50%': {
            opacity: '0.6',
            filter: 'drop-shadow(0 0 4px rgba(0, 240, 255, 0.2))',
          },
        },
        'neon-border': {
          '0%, 100%': {
            'border-color': 'rgba(0, 240, 255, 0.8)',
            'box-shadow': '0 0 15px rgba(0, 240, 255, 0.3)',
          },
          '50%': {
            'border-color': 'rgba(0, 255, 136, 0.8)',
            'box-shadow': '0 0 15px rgba(0, 255, 136, 0.3)',
          },
        },
        float: {
          '0%, 100%': { transform: 'translateY(0px)' },
          '50%': { transform: 'translateY(-6px)' },
        },
      },
      boxShadow: {
        'neon-cyan': '0 0 20px -3px rgba(0, 240, 255, 0.45)',
        'neon-emerald': '0 0 20px -3px rgba(0, 255, 136, 0.45)',
        'neon-purple': '0 0 20px -3px rgba(168, 85, 247, 0.45)',
        'card-elevated': '0 10px 30px -10px rgba(0, 0, 0, 0.08), 0 2px 8px -2px rgba(0, 0, 0, 0.04)',
      },
    },
  },
  plugins: [],
};
