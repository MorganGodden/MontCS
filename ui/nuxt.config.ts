import { writeFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'

// The app is a single page served by app.py. In development, `npm run dev` sends the API to it.
const api = ['/state', '/song', '/files', '/draft', '/demos', '/music', '/start', '/export', '/videos', '/shrink']

export default defineNuxtConfig({
  modules: ['@nuxt/ui'],
  ssr: false,
  css: ['~/assets/css/main.css'],
  app: { head: {
    title: 'CS2 montage', htmlAttrs: { lang: 'en' },
    // inline, because app.py serves no other files at the root
    link: [{ rel: 'icon', href: `data:image/svg+xml,${encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><rect width="16" height="16" rx="4" fill="#0c0c0e"/><circle cx="8" cy="8" r="4" fill="#ff6a1a"/></svg>')}` }],
  } },
  colorMode: { preference: 'dark' },
  // app.py serves the built page without an icon server, so the icons Nuxt UI uses here go in the bundle
  icon: { provider: 'none', clientBundle: { scan: true, icons: ['lucide:chevron-down', 'lucide:check', 'lucide:minus', 'lucide:loader-circle', 'lucide:x'] } },
  vite: {
    server: { proxy: Object.fromEntries(api.map(path => [path, { target: 'http://127.0.0.1:5730', changeOrigin: true }])) },
    // The licences of every package in the page's bundle, for THIRD_PARTY_NOTICES.txt (scripts/notices.py).
    // Vite lists them, but Nuxt leaves the file out of its output, so it is taken from the bundle into .nuxt/.
    environments: { client: { build: { license: { fileName: 'licenses.md' } } } },
    plugins: [{
      name: 'montcs:licences',
      generateBundle: { order: 'post', handler(_, bundle) {
        const list = bundle['licenses.md']
        if (list?.type === 'asset') writeFileSync(fileURLToPath(new URL('.nuxt/licenses.md', import.meta.url)), list.source)
      } },
    }],
  },
  compatibilityDate: '2026-12-01',
})
