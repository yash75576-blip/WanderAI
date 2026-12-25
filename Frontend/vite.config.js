import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

// https://vite.dev/config/
export default defineConfig({
  plugins: [react()],
  // Google's sign-in button needs the page address when testing over plain http.
  server: { headers: { 'Referrer-Policy': 'no-referrer-when-downgrade' } },
})
