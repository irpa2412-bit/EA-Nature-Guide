import { defineConfig } from 'vite';
import { VitePWA } from 'vite-plugin-pwa';
export default defineConfig({
  base: process.env.CAPACITOR_BUILD ? './' : (process.env.GITHUB_ACTIONS ? '/EA-Nature-Guide/' : '/'),
  plugins: [VitePWA({
    registerType: 'autoUpdate',
    includeAssets: ['favicon.svg','icon-192.png','icon-512.png','maskable-512.png','apple-touch-icon.png','download.html'],
    manifest: {
      id: './', name:'East Africa Nature Guide', short_name:'EA Nature',
      description:'Offline-first East African field guide with source-attributed open biodiversity media.',
      theme_color:'#244b37', background_color:'#f6f7f2', display:'standalone',
      start_url:'./', scope:'./',
      icons:[
        {src:'icon-192.png',sizes:'192x192',type:'image/png',purpose:'any'},
        {src:'icon-512.png',sizes:'512x512',type:'image/png',purpose:'any'},
        {src:'maskable-512.png',sizes:'512x512',type:'image/png',purpose:'maskable'},
        {src:'apple-touch-icon.png',sizes:'180x180',type:'image/png',purpose:'any'}
      ]
    },
    workbox: {
      cacheId:'ea-nature-guide-v324',
      cleanupOutdatedCaches:true,
      skipWaiting:true,
      clientsClaim:true,
      maximumFileSizeToCacheInBytes:50*1024*1024,
      globPatterns:['**/*.{js,css,html,svg,webmanifest}'],
      navigateFallback:'index.html',
      navigateFallbackDenylist:[/^\/(?:EA-Nature-Guide\/)?data\//],
      runtimeCaching:[
        {urlPattern:/^https:\/\/api\.gbif\.org\//,handler:'NetworkFirst',options:{cacheName:'ea-nature-gbif-api-v324',networkTimeoutSeconds:4,expiration:{maxEntries:100,maxAgeSeconds:86400}}},
        {urlPattern:/\.(?:jpg|jpeg|png|webp|ogg|oga|mp3|wav|flac)(?:\?.*)?$/i,handler:'CacheFirst',options:{cacheName:'ea-nature-media-v324',expiration:{maxEntries:100,maxAgeSeconds:2592000},cacheableResponse:{statuses:[0,200]}}}
      ]
    }
  })]
});
