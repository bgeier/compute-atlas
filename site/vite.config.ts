import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Served from a subpath on GitHub Pages; set ATLAS_BASE=/ to serve from a domain root.
const base = process.env.ATLAS_BASE || '/compute-atlas/';

export default defineConfig({
  base: base.endsWith('/') ? base : base + '/',
  plugins: [react()],
  // MapLibre alone is ~1 MB minified; it loads after the panel, in its own chunk.
  build: { outDir: 'dist', emptyOutDir: true, chunkSizeWarningLimit: 1200 },
});
