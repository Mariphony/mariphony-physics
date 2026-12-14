import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  build: {
    // three.js and echarts are large single-purpose vendor bundles.
    chunkSizeWarningLimit: 1200,
  },
})
