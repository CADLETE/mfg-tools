import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import type { Plugin } from 'vite';
import { defineConfig } from 'vitest/config';

/** Dev only: lets the exporter page (/?export=showcase) save the landing-page board textures into public/showcase. */
function showcaseSaver(): Plugin {
  return {
    name: 'showcase-saver',
    apply: 'serve',
    configureServer(server) {
      server.middlewares.use('/__showcase', (req, res) => {
        const name = new URL(req.url ?? '', 'http://localhost').searchParams.get('name') ?? '';
        if (req.method !== 'POST' || !/^[a-z0-9][a-z0-9._-]*$/i.test(name)) {
          res.statusCode = 400;
          res.end('bad request');
          return;
        }
        const chunks: Buffer[] = [];
        req.on('data', (c: Buffer) => chunks.push(c));
        req.on('end', () => {
          const dir = join(server.config.root, 'public', 'showcase');
          mkdirSync(dir, { recursive: true });
          writeFileSync(join(dir, name), Buffer.concat(chunks));
          res.end('ok');
        });
      });
    },
  };
}

// VITE_BASE lets the tool be served from a sub-path (for example /pcb-quote-app/) when embedded later.
// In development, /api is proxied to the analysis service so the browser sees one origin.
export default defineConfig({
  base: process.env.VITE_BASE ?? '/',
  plugins: [react(), tailwindcss(), showcaseSaver()],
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
