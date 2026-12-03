import { defineConfig } from 'vite';
import { VitePWA } from 'vite-plugin-pwa';
export default defineConfig({
  base: process.env.GITHUB_ACTIONS ? '/EA-Nature-Guide/' : '/',
  plugins: [VitePWA({
    registerType: 'autoUpdate',
    includeAssets: ['favicon.svg','icon-192.svg','icon-512.svg','maskable-512.svg','apple-touch-icon.svg'],
    manifest: {
      id: './', name:'East Africa Nature Guide', short_name:'EA Nature',
      description:'Offline-first East African field guide with source-attributed open biodiversity media.',
      theme_color:'#244b37', background_color:'#f6f7f2', display:'standalone',
      start_url:'./', scope:'./',
      icons:[
        {src:'icon-192.svg',sizes:'192x192',type:'image/svg+xml',purpose:'any'},
        {src:'icon-512.svg',sizes:'512x512',type:'image/svg+xml',purpose:'any'},
        {src:'maskable-512.svg',sizes:'512x512',type:'image/svg+xml',purpose:'maskable'},
        {src:'apple-touch-icon.svg',sizes:'180x180',type:'image/svg+xml',purpose:'any'}
      ]
    },
    workbox: {
      maximumFileSizeToCacheInBytes:50*1024*1024,
      globPatterns:['**/*.{js,css,html,svg,webmanifest,json}'],
      navigateFallback:'index.html',
      navigateFallbackDenylist:[/^\\/data\\//],
      runtimeCaching:[
        {urlPattern:/^https:\\/\\/api\\.gbif\\.org\\//,handler:'NetworkFirst',options:{cacheName:'gbif-api',networkTimeoutSeconds:4,expiration:{maxEntries:100,maxAgeSeconds:86400}}},
        {urlPattern:/\\/data\\/.*\\.json$/,handler:'CacheFirst',options:{cacheName:'nature-data-packs',expiration:{maxEntries:20,maxAgeSeconds:2592000}}},
        {urlPattern:/\\.(?:jpg|jpeg|png|webp|ogg|oga|mp3|wav|flac)(?:\\?.*)?$/i,handler:'CacheFirst',options:{cacheName:'nature-media-on-demand',expiration:{maxEntries:100,maxAgeSeconds:2592000},cacheableResponse:{statuses:[0,200]}}}
      ]
    }
  })]
});