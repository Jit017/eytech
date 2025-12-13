module.exports = {
    content: [
      "./pages/*.{html,js}",
      "./index.html",
      "./src/**/*.{html,js,jsx,ts,tsx}",
      "./components/**/*.{html,js,jsx,ts,tsx}"
    ],
    theme: {
      extend: {
        colors: {
          // Primary Colors
          primary: {
            DEFAULT: "#2563EB", // blue-600
            50: "#EFF6FF", // blue-50
            100: "#DBEAFE", // blue-100
            200: "#BFDBFE", // blue-200
            300: "#93C5FD", // blue-300
            400: "#60A5FA", // blue-400
            500: "#3B82F6", // blue-500
            600: "#2563EB", // blue-600
            700: "#1D4ED8", // blue-700
            800: "#1E40AF", // blue-800
            900: "#1E3A8A", // blue-900
          },
          // Secondary Colors
          secondary: {
            DEFAULT: "#10B981", // emerald-500
            50: "#ECFDF5", // emerald-50
            100: "#D1FAE5", // emerald-100
            200: "#A7F3D0", // emerald-200
            300: "#6EE7B7", // emerald-300
            400: "#34D399", // emerald-400
            500: "#10B981", // emerald-500
            600: "#059669", // emerald-600
            700: "#047857", // emerald-700
            800: "#065F46", // emerald-800
            900: "#064E3B", // emerald-900
          },
          // Accent Colors
          accent: {
            DEFAULT: "#8B5CF6", // violet-500
            50: "#F5F3FF", // violet-50
            100: "#EDE9FE", // violet-100
            200: "#DDD6FE", // violet-200
            300: "#C4B5FD", // violet-300
            400: "#A78BFA", // violet-400
            500: "#8B5CF6", // violet-500
            600: "#7C3AED", // violet-600
            700: "#6D28D9", // violet-700
            800: "#5B21B6", // violet-800
            900: "#4C1D95", // violet-900
          },
          // Background Colors
          background: "#0F172A", // slate-900
          surface: {
            DEFAULT: "#1E293B", // slate-800
            light: "#334155", // slate-700
            lighter: "#475569", // slate-600
          },
          // Text Colors
          text: {
            primary: "#F8FAFC", // slate-50
            secondary: "#94A3B8", // slate-400
            muted: "#64748B", // slate-500
          },
          // Status Colors
          success: "#059669", // emerald-600
          warning: "#D97706", // amber-600
          error: "#DC2626", // red-600
        },
        fontFamily: {
          sans: ['Inter', 'system-ui', 'sans-serif'],
          mono: ['JetBrains Mono', 'Menlo', 'Monaco', 'monospace'],
          inter: ['Inter', 'system-ui', 'sans-serif'],
          jetbrains: ['JetBrains Mono', 'Menlo', 'Monaco', 'monospace'],
        },
        fontSize: {
          'fluid-xs': 'clamp(0.75rem, 0.7rem + 0.25vw, 0.875rem)',
          'fluid-sm': 'clamp(0.875rem, 0.8rem + 0.375vw, 1rem)',
          'fluid-base': 'clamp(1rem, 0.9rem + 0.5vw, 1.125rem)',
          'fluid-lg': 'clamp(1.125rem, 1rem + 0.625vw, 1.25rem)',
          'fluid-xl': 'clamp(1.25rem, 1.1rem + 0.75vw, 1.5rem)',
          'fluid-2xl': 'clamp(1.5rem, 1.3rem + 1vw, 1.875rem)',
          'fluid-3xl': 'clamp(1.875rem, 1.6rem + 1.375vw, 2.25rem)',
          'fluid-4xl': 'clamp(2.25rem, 1.9rem + 1.75vw, 3rem)',
        },
        backgroundImage: {
          'gradient-primary': 'linear-gradient(135deg, #2563EB 0%, #10B981 100%)',
          'gradient-accent': 'linear-gradient(135deg, #8B5CF6 0%, #2563EB 100%)',
          'gradient-surface': 'linear-gradient(135deg, rgba(30, 41, 59, 0.8) 0%, rgba(15, 23, 42, 0.9) 100%)',
          'gradient-radial': 'radial-gradient(var(--tw-gradient-stops))',
        },
        boxShadow: {
          'soft': '0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06)',
          'medium': '0 10px 15px -3px rgba(0, 0, 0, 0.1), 0 4px 6px -2px rgba(0, 0, 0, 0.05)',
          'strong': '0 20px 25px -5px rgba(0, 0, 0, 0.1), 0 10px 10px -5px rgba(0, 0, 0, 0.04)',
          'glow-primary': '0 0 20px rgba(37, 99, 235, 0.3)',
          'glow-secondary': '0 0 20px rgba(16, 185, 129, 0.3)',
          'glow-accent': '0 0 20px rgba(139, 92, 246, 0.3)',
          'glow-primary-strong': '0 0 30px rgba(37, 99, 235, 0.5)',
          'glow-secondary-strong': '0 0 30px rgba(16, 185, 129, 0.5)',
          'glow-accent-strong': '0 0 30px rgba(139, 92, 246, 0.5)',
        },
        animation: {
          'float': 'float 3s ease-in-out infinite',
          'fade-in-up': 'fadeInUp 0.4s ease-out',
          'glow': 'glow 2s ease-in-out infinite alternate',
          'pulse-slow': 'pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite',
        },
        keyframes: {
          float: {
            '0%, 100%': { transform: 'translateY(0px)' },
            '50%': { transform: 'translateY(-10px)' },
          },
          fadeInUp: {
            'from': {
              opacity: '0',
              transform: 'translateY(20px)',
            },
            'to': {
              opacity: '1',
              transform: 'translateY(0)',
            },
          },
          glow: {
            '0%, 100%': { boxShadow: '0 0 20px rgba(37, 99, 235, 0.3)' },
            '50%': { boxShadow: '0 0 30px rgba(37, 99, 235, 0.5)' },
          },
        },
        transitionTimingFunction: {
          'smooth': 'cubic-bezier(0.4, 0, 0.2, 1)',
        },
        transitionDuration: {
          '200': '200ms',
          '400': '400ms',
        },
        backdropBlur: {
          'xs': '2px',
          'sm': '4px',
          'md': '12px',
          'lg': '16px',
          'xl': '24px',
        },
        spacing: {
          '18': '4.5rem',
          '88': '22rem',
          '128': '32rem',
        },
        borderRadius: {
          'xl': '0.75rem',
          '2xl': '1rem',
          '3xl': '1.5rem',
        },
        zIndex: {
          '60': '60',
          '70': '70',
          '80': '80',
          '90': '90',
          '100': '100',
        },
      },
    },
    plugins: [
      function({ addUtilities }) {
        const newUtilities = {
          '.glass': {
            background: 'rgba(30, 41, 59, 0.7)',
            backdropFilter: 'blur(16px)',
            WebkitBackdropFilter: 'blur(16px)',
            border: '1px solid rgba(255, 255, 255, 0.1)',
          },
          '.glass-light': {
            background: 'rgba(51, 65, 85, 0.5)',
            backdropFilter: 'blur(12px)',
            WebkitBackdropFilter: 'blur(12px)',
            border: '1px solid rgba(255, 255, 255, 0.05)',
          },
          '.transition-smooth': {
            transition: 'all 200ms cubic-bezier(0.4, 0, 0.2, 1)',
          },
          '.transition-smooth-slow': {
            transition: 'all 400ms cubic-bezier(0.4, 0, 0.2, 1)',
          },
        }
        addUtilities(newUtilities)
      }
    ],
  }