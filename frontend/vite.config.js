import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import fs from 'node:fs'
import path from 'node:path'

// Serves ../assets (your logo: assets/alwafra-logo.png) at /assets in dev and copies it on build.
const assetsDir = path.resolve(__dirname, '../assets')
const brandAssets = () => ({
  name: 'brand-assets',
  configureServer(server) {
    server.middlewares.use('/assets', (req, res, next) => {
      const f = path.join(assetsDir, decodeURIComponent((req.url || '').split('?')[0]))
      if (f.startsWith(assetsDir) && fs.existsSync(f) && fs.statSync(f).isFile()) return fs.createReadStream(f).pipe(res)
      next()
    })
  },
  closeBundle() {
    if (!fs.existsSync(assetsDir)) return
    fs.cpSync(assetsDir, path.resolve(__dirname, 'dist/assets'), { recursive: true, force: false })
  },
})

export default defineConfig({
  plugins: [react(), brandAssets()],
  server: { port: 5173, proxy: { '/api': 'http://localhost:8000' } },
  build: { chunkSizeWarningLimit: 5000 },
})
