/** @type {import('tailwindcss').Config} */
module.exports = {
  content: [
    './app/**/*.{js,ts,jsx,tsx,mdx}',
    './components/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        background: '#0B0F19',
        card: '#131B2E',
        'card-border': '#1E293B',
        primary: {
          50: '#F0FDF4',
          500: '#10B981',
          600: '#059669',
          700: '#047857',
        },
        accent: {
          500: '#6366F1',
          600: '#4F46E5',
        },
        warning: '#F59E0B',
        danger: '#EF4444',
        surface: '#1E293B',
      },
    },
  },
  plugins: [],
};
