/** @type {import('tailwindcss').Config} */
export default {
    content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
    darkMode: 'class',
    theme: {
        extend: {
            colors: {
                brand: {
                    50: '#e6fcf5',
                    100: '#c3fae8',
                    200: '#96f2d7',
                    300: '#63e6be',
                    400: '#38d9a9',
                    500: '#20c997',
                    600: '#12b886',
                    700: '#0ca678',
                    800: '#099268',
                    900: '#087f5b',
                },
                slate: {
                    850: '#172033',
                    950: '#0a0f1a',
                },
            },
            fontFamily: {
                sans: ['Inter', 'system-ui', 'sans-serif'],
                mono: ['JetBrains Mono', 'monospace'],
            },
            backdropBlur: {
                xs: '2px',
            },
            animation: {
                'glow': 'glow 2s ease-in-out infinite alternate',
                'slide-up': 'slideUp 0.5s ease-out',
                'fade-in': 'fadeIn 0.3s ease-out',
            },
            keyframes: {
                glow: {
                    '0%': { boxShadow: '0 0 5px rgba(32, 201, 151, 0.2)' },
                    '100%': { boxShadow: '0 0 20px rgba(32, 201, 151, 0.4)' },
                },
                slideUp: {
                    '0%': { transform: 'translateY(20px)', opacity: '0' },
                    '100%': { transform: 'translateY(0)', opacity: '1' },
                },
                fadeIn: {
                    '0%': { opacity: '0' },
                    '100%': { opacity: '1' },
                },
            },
        },
    },
    plugins: [],
}
