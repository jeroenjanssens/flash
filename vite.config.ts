import { svelte } from '@sveltejs/vite-plugin-svelte'
import { readdirSync, statSync } from 'node:fs'
import { join } from 'node:path'
import type { Plugin } from 'vite'
import { VitePWA } from 'vite-plugin-pwa'
import { defineConfig } from 'vitest/config'

const BASE = '/'
/** The GitHub Actions run number that built this version (set in CI), or "dev". */
const VERSION = process.env.FLASH_VERSION || 'dev'

/**
 * Built-in decks whose pronunciation is too big to download in one go when the app is installed
 * (more than `limit` bytes): their clips are stored the first time they're played instead.
 */
function bigAudioDecks(limit = 10 * 1024 * 1024): string[] {
  const size = (dir: string): number =>
    readdirSync(dir, { withFileTypes: true }).reduce(
      (n, e) => n + (e.isDirectory() ? size(join(dir, e.name)) : statSync(join(dir, e.name)).size),
      0,
    )
  const decks = 'public/decks'
  return readdirSync(decks, { withFileTypes: true })
    .filter((e) => e.isDirectory())
    .map((e) => e.name)
    .filter((name) => {
      try {
        return size(join(decks, name, 'media', 'audio')) > limit
      } catch {
        return false
      }
    })
}
const BIG_AUDIO = bigAudioDecks()

/** Write version.json, which the app fetches to see whether a newer version is out. */
function versionFile(): Plugin {
  return {
    name: 'flash-version',
    apply: 'build',
    generateBundle() {
      this.emitFile({
        type: 'asset',
        fileName: 'version.json',
        source: JSON.stringify({ version: VERSION }),
      })
    },
  }
}

export default defineConfig({
  base: BASE,
  define: { __APP_VERSION__: JSON.stringify(VERSION) },
  plugins: [
    svelte(),
    versionFile(),
    VitePWA({
      registerType: 'prompt',
      injectRegister: false,
      includeAssets: ['favicon.svg', 'icons/apple-touch-icon.png'],
      manifest: {
        name: 'Flash — flashcards',
        short_name: 'Flash',
        description: 'Flashcards with spaced repetition, made for kids.',
        lang: 'nl',
        start_url: BASE,
        scope: BASE,
        display: 'standalone',
        orientation: 'any',
        background_color: '#fff8ef',
        theme_color: '#3b5bdb',
        categories: ['education', 'kids'],
        icons: [
          { src: 'icons/icon-192.png', sizes: '192x192', type: 'image/png' },
          { src: 'icons/icon-512.png', sizes: '512x512', type: 'image/png' },
          {
            src: 'icons/maskable-512.png',
            sizes: '512x512',
            type: 'image/png',
            purpose: 'maskable',
          },
        ],
      },
      workbox: {
        // The app shell and the built-in decks; decks from the library live in IndexedDB. The
        // pronunciation of big decks isn't downloaded up front (see bigAudioDecks).
        globPatterns: ['**/*.{js,css,html,svg,woff2,png,webp,mp3,json}'],
        globIgnores: [
          '**/node_modules/**',
          'version.json',
          ...BIG_AUDIO.map((deck) => `decks/${deck}/media/audio/**`),
        ],
        runtimeCaching: [
          {
            // A clip that isn't in the download is kept once it's been played (or preloaded), so
            // it works offline from then on; a newer version is fetched in the background.
            urlPattern: /\/decks\/[^/]+\/media\/audio\/.+\.mp3$/,
            handler: 'StaleWhileRevalidate',
            options: {
              cacheName: 'deck-audio',
              expiration: { maxEntries: 20000 },
              cacheableResponse: { statuses: [0, 200] },
            },
          },
        ],
        maximumFileSizeToCacheInBytes: 4 * 1024 * 1024,
        navigateFallback: `${BASE}index.html`,
      },
    }),
  ],
  resolve: process.env.VITEST ? { conditions: ['browser'] } : undefined,
  test: {
    environment: 'jsdom',
    include: ['tests/unit/**/*.test.ts'],
    setupFiles: ['tests/unit/setup.ts'],
  },
})
