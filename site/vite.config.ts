import { defineConfig, type Plugin } from 'vite';
import react from '@vitejs/plugin-react';

// Served from a subpath on GitHub Pages; set ATLAS_BASE=/ to serve from a domain root.
const slash = (s: string) => (s.endsWith('/') ? s : s + '/');
const base = slash(process.env.ATLAS_BASE || '/compute-atlas/');
// The public URL of the base, for canonical and og: links (scripts/prerender.mjs reads it too).
const siteUrl = slash(process.env.ATLAS_SITE_URL || 'https://bgeier.github.io/compute-atlas/');

/** Fills __ATLAS_SITE_URL__ and __ATLAS_BASE__ in index.html. */
const atlasHtml = (): Plugin => ({
  name: 'atlas-html',
  transformIndexHtml: (html) => html.replaceAll('__ATLAS_SITE_URL__', siteUrl).replaceAll('__ATLAS_BASE__', base),
});

export default defineConfig({
  base,
  plugins: [react(), atlasHtml()],
  // MapLibre alone is ~1 MB minified; it loads after the panel, in its own chunk.
  build: { outDir: 'dist', emptyOutDir: true, chunkSizeWarningLimit: 1200 },
});
