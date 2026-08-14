import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'
import fs from 'fs'

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  server: {
    port: 5173,
    proxy: {
      '/api': {
        target: 'http://backend:8000',
        changeOrigin: true,
      },
      '/webhooks': {
        target: 'http://backend:8000',
        changeOrigin: true,
      },
      '/webhook': {
        target: 'http://backend:8000/api/webhooks/stripe',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/webhook/, '')
      },
      '^/book/': {
        target: 'http://backend:8000',
        changeOrigin: true,
      },
    },
    // Add SPA fallback using Vite's configureServer hook
    configureServer: (server) => {
      server.middlewares.use((req, res, next) => {
        // Skip API routes and static files
        if (req.url?.startsWith('/api') || 
            req.url?.startsWith('/webhooks') || 
            req.url?.startsWith('/webhook') || 
            req.url?.startsWith('/book') ||
            req.url?.includes('.')) {
          return next()
        }
        
        // Serve index.html for all other routes (SPA fallback)
        const indexPath = path.resolve(__dirname, 'index.html')
        try {
          const indexContent = fs.readFileSync(indexPath, 'utf-8')
          res.setHeader('Content-Type', 'text/html')
          res.end(indexContent)
        } catch (e) {
          next()
        }
      })
    }
  },
  build: {
    outDir: 'dist',
  },
})
