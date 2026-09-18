import { sveltekit } from '@sveltejs/kit/vite';
import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'vite';

export default defineConfig({
  plugins: [tailwindcss(), sveltekit()],
  // shared/design (motion.json, tile.svg) is imported by lib/motion.ts and Tile.svelte;
  // the dev server must be allowed to serve it from outside web/
  server: { fs: { allow: ['..'] } }
});
