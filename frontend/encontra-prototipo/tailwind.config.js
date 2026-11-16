/** tailwind.config.js · Tailwind 3 — reconstruído da página 14 do design system */
export default {
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: { app: 'var(--color-bg-app)', surface: 'var(--color-bg-surface)', sidebar: 'var(--color-bg-sidebar)', subtle: 'var(--color-bg-subtle)' },
        text: { primary: 'var(--color-text-primary)', secondary: 'var(--color-text-secondary)', muted: 'var(--color-text-muted)', inverse: 'var(--color-text-inverse)' },
        border: { default: 'var(--color-border-default)', strong: 'var(--color-border-strong)' },
        brand: { primary: 'var(--color-brand-primary)', 'primary-hover': 'var(--color-brand-primary-hover)', accent: 'var(--color-brand-accent)' },
        focus: { ring: 'var(--color-focus-ring)' },
        feedback: { success: 'var(--color-feedback-success)', warning: 'var(--color-feedback-warning)', danger: 'var(--color-feedback-danger)', info: 'var(--color-feedback-info)' },
        citation: { bg: 'var(--color-citation-bg)', text: 'var(--color-citation-text)' },
        highlight: { source: 'var(--color-highlight-source)' },
        status: {
          depositado: { bg: 'var(--color-status-depositado-bg)', text: 'var(--color-status-depositado-text)', icon: 'var(--color-status-depositado-icon)' },
          publicado: { bg: 'var(--color-status-publicado-bg)', text: 'var(--color-status-publicado-text)', icon: 'var(--color-status-publicado-icon)' },
          'em-exame': { bg: 'var(--color-status-em-exame-bg)', text: 'var(--color-status-em-exame-text)', icon: 'var(--color-status-em-exame-icon)' },
          exigencia: { bg: 'var(--color-status-exigencia-bg)', text: 'var(--color-status-exigencia-text)', icon: 'var(--color-status-exigencia-icon)' },
          concedida: { bg: 'var(--color-status-concedida-bg)', text: 'var(--color-status-concedida-text)', icon: 'var(--color-status-concedida-icon)' },
          indeferida: { bg: 'var(--color-status-indeferida-bg)', text: 'var(--color-status-indeferida-text)', icon: 'var(--color-status-indeferida-icon)' },
          arquivada: { bg: 'var(--color-status-arquivada-bg)', text: 'var(--color-status-arquivada-text)', icon: 'var(--color-status-arquivada-icon)' },
          extinta: { bg: 'var(--color-status-extinta-bg)', text: 'var(--color-status-extinta-text)', icon: 'var(--color-status-extinta-icon)' },
        },
      },
      fontFamily: {
        display: ['var(--font-display)'],
        body: ['var(--font-body)'],
        mono: ['var(--font-mono)'],
      },
      fontSize: {
        xs: ['var(--text-xs-size)', { lineHeight: 'var(--text-xs-line)', fontWeight: 'var(--text-xs-weight)' }],
        sm: ['var(--text-sm-size)', { lineHeight: 'var(--text-sm-line)', fontWeight: 'var(--text-sm-weight)' }],
        base: ['var(--text-base-size)', { lineHeight: 'var(--text-base-line)', fontWeight: 'var(--text-base-weight)' }],
        lg: ['var(--text-lg-size)', { lineHeight: 'var(--text-lg-line)', fontWeight: 'var(--text-lg-weight)' }],
        xl: ['var(--text-xl-size)', { lineHeight: 'var(--text-xl-line)', fontWeight: 'var(--text-xl-weight)' }],
        '2xl': ['var(--text-2xl-size)', { lineHeight: 'var(--text-2xl-line)', fontWeight: 'var(--text-2xl-weight)' }],
        '3xl': ['var(--text-3xl-size)', { lineHeight: 'var(--text-3xl-line)', fontWeight: 'var(--text-3xl-weight)' }],
      },
      spacing: {
        1: 'var(--space-1)', 2: 'var(--space-2)', 3: 'var(--space-3)', 4: 'var(--space-4)',
        5: 'var(--space-5)', 6: 'var(--space-6)', 7: 'var(--space-7)', 8: 'var(--space-8)',
        9: 'var(--space-9)', 10: 'var(--space-10)', 11: 'var(--space-11)', 12: 'var(--space-12)',
      },
      borderRadius: {
        sm: 'var(--radius-sm)', md: 'var(--radius-md)',
        lg: 'var(--radius-lg)', full: 'var(--radius-full)',
      },
      boxShadow: {
        sm: 'var(--shadow-sm)', md: 'var(--shadow-md)', lg: 'var(--shadow-lg)',
      },
      width: {
        sidebar: 'var(--width-sidebar)', chat: 'var(--width-chat)', panel: 'var(--width-panel)',
      },
      maxWidth: {
        chat: 'var(--width-chat)',
      },
    },
  },
  plugins: [],
};
