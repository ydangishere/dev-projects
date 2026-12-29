import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

// The browser reaches the local Ollama server through this path, so nothing leaves the computer.
const proxy = { '/ollama': { target: 'http://127.0.0.1:11434', changeOrigin: true, rewrite: (p: string) => p.replace(/^\/ollama/, '') } };

export default defineConfig(({ mode }) => ({
  // "pages" builds the online demo, served from a subfolder of the GitHub Pages site.
  base: mode === 'pages' ? '/dev-projects/medic-demo/' : '/',
  plugins: [react()],
  server: { host: '127.0.0.1', port: 5180, strictPort: true, proxy },
  preview: { host: '127.0.0.1', port: 5181, strictPort: true, proxy },
  build: { chunkSizeWarningLimit: 1200 },
  test: { include: ['tests/**/*.test.ts'] },
}));
