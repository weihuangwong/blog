import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';

// The deploy workflow fills these in from your GitHub Pages settings, so adding
// a custom domain there needs no change here.
export default defineConfig({
  site: process.env.SITE_URL || 'http://localhost:4321',
  base: process.env.BASE_PATH || '/',
  trailingSlash: 'always',
  integrations: [sitemap()],
});
