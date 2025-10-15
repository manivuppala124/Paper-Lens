import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    host: '0.0.0.0',
    allowedHosts: [
      'paperlens.preview.emergentagent.com', // allow your preview domain
      'localhost', 
      '127.0.0.1'
    ],
    hmr: {
      clientPort: 443
    }
  }
})
