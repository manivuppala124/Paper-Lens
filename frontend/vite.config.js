import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    host: '0.0.0.0',
<<<<<<< HEAD
    allowedHosts: [
      'paperlens.preview.emergentagent.com', // allow your preview domain
      'localhost', 
      '127.0.0.1'
    ],
=======
>>>>>>> 06fed87f0ddc2180810feb2b99f1cd40e9b0ebba
    hmr: {
      clientPort: 443
    }
  }
})
