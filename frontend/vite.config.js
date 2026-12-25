import { defineConfig, loadEnv } from 'vite'
import react from '@vitejs/plugin-react'

// In the production build, tell the browser exactly where code, styles and data may come from.
// (Not applied in `npm run dev`, because the dev server injects inline scripts.)
function contentSecurityPolicy(apiOrigin) {
  const policy = [
    "default-src 'self'",
    "script-src 'self'",
    "style-src 'self'",
    "img-src 'self' data:",
    "font-src 'self'",
    `connect-src 'self' ${apiOrigin}`,
    "object-src 'none'",
    "base-uri 'self'",
    "form-action 'self'",
  ].join('; ')
  return {
    name: 'csp-meta',
    apply: 'build',
    transformIndexHtml: (html) =>
      html.replace('</head>', `    <meta http-equiv="Content-Security-Policy" content="${policy}" />\n  </head>`),
  }
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), '')
  const apiOrigin = new URL(env.VITE_API_URL || 'http://localhost:8000').origin
  return {
    plugins: [react(), contentSecurityPolicy(apiOrigin)],
    build: { sourcemap: false }, // source maps would publish the original code
    // The dev server listens on this machine only, and sends the same basic safety headers.
    server: { host: 'localhost', headers: { 'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer' } },
    preview: { host: 'localhost' },
  }
})
