import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vitest/config';

// VITE_BASE lets the tool be served from a sub-path (for example /pcb-quote-app/) when embedded later.
// In development, /api is proxied to the analysis service so the browser sees one origin.
export default defineConfig({
  base: process.env.VITE_BASE ?? '/',
  plugins: [react(), tailwindcss()],
  // The STEP reader runs in a module worker and loads OpenCascade as a separate .wasm file.
  worker: { format: 'es' },
  optimizeDeps: { include: ['occt-import-js'] },
  server: {
    port: 5173,
    proxy: { '/api': { target: process.env.VITE_API_PROXY ?? 'http://127.0.0.1:8000', changeOrigin: false } },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test-setup.ts'],
    css: false,
  },
});
