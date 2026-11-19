import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'

// Skip the proxy for browser page navigation (HTML requests) so the SPA
// router handles routes like /admin, /orders, /feedback. Only XHR / fetch
// requests (which set Accept: application/json or X-Requested-With) are
// proxied to the backend.
function apiOnly(target) {
  return {
    target,
    changeOrigin: true,
    bypass(req) {
      const accept = req.headers['accept'] || ''
      if (accept.includes('text/html')) {
        return req.url // serve the SPA instead of proxying
      }
      return null
    },
  }
}

const BACKEND = 'http://localhost:8000'

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    allowedHosts: true, // allow ngrok and other tunnel hosts
    proxy: {
      '/auth': apiOnly(BACKEND),
      '/products': apiOnly(BACKEND),
      '/orders': apiOnly(BACKEND),
      '/payment': apiOnly(BACKEND),
      '/feedback': apiOnly(BACKEND),
      '/admin': apiOnly(BACKEND),
    },
  },
})
