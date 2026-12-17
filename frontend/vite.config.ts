import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

const backendTarget = process.env.VITE_BACKEND_PROXY_TARGET || 'http://127.0.0.1:8000'

const apiProxy = {
  '/health': { target: backendTarget, changeOrigin: true },
  '/ask': {
    target: backendTarget,
    changeOrigin: true,
    // Keep browser GET /ask (SPA route) separate from FastAPI POST /ask API requests
    bypass(req: { method?: string; headers?: { accept?: string } }) {
      const accept = req.headers?.accept ?? ''
      if (req.method === 'GET' && accept.includes('text/html')) {
        return '/index.html'
      }
      return undefined
    },
  },
  '/retrieve': { target: backendTarget, changeOrigin: true },
  '/generate': { target: backendTarget, changeOrigin: true },
  '/regulatory': { target: backendTarget, changeOrigin: true },
  '/company': {
    target: backendTarget,
    changeOrigin: true,
    // Keep browser GET /company route (SPA page) separate from FastAPI /company/* API endpoints
    bypass(req: { url?: string; headers?: { accept?: string } }) {
      const url = req.url ?? ''
      const accept = req.headers?.accept ?? ''
      if (accept.includes('text/html') && (url === '/company' || url.startsWith('/company?'))) {
        return '/index.html'
      }
      return undefined
    },
  },
  '/insurance': {
    target: backendTarget,
    changeOrigin: true,
    // Keep browser GET /insurance route (SPA page) separate from FastAPI /insurance/* API endpoints
    bypass(req: { url?: string; headers?: { accept?: string } }) {
      const url = req.url ?? ''
      const accept = req.headers?.accept ?? ''
      if (accept.includes('text/html') && (url === '/insurance' || url.startsWith('/insurance?'))) {
        return '/index.html'
      }
      return undefined
    },
  },
}

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: apiProxy,
  },
  preview: {
    port: 4173,
    proxy: apiProxy,
  },
})
