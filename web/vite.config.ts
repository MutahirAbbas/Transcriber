import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  // two pages: the app (index.html) and the public landing page (landing.html), which shares
  // the tokens but none of the app's code, so it loads without the router or the API client
  build: { rollupOptions: { input: { main: 'index.html', landing: 'landing.html' } } },
  server: {
    proxy: { '/api': 'http://localhost:8000' },
  },
})
