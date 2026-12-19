import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';

// Link previews need the full address of the image. Vercel tells the build its own address.
const site = `https://${process.env.VERCEL_PROJECT_PRODUCTION_URL ?? 'localhost'}`;

export default defineConfig({
  plugins: [react(), { name: 'site-address', transformIndexHtml: (html) => html.replaceAll('%SITE%', site) }],
  // in development, api/report.py runs on port 8000; on Vercel it is served at the same path
  server: { proxy: { '/api': 'http://127.0.0.1:8000' } },
});
