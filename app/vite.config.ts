import { defineConfig } from 'vite';
import { VitePWA } from 'vite-plugin-pwa';
export default defineConfig({
  define: { __APP_BUILD__: JSON.stringify(process.env.GITHUB_RUN_NUMBER || 'local') },
  base: process.env.CAPACITOR_BUILD ? './' : (process.env.GITHUB_ACTIONS ? '/EA-Nature-Guide/' : '/'),
  plugins: [VitePWA({
    registerType: 'prompt',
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
      cacheId:'ea-nature-guide-v' + (process.env.GITHUB_RUN_NUMBER || 'local'),
      cleanupOutdatedCaches:true,
      skipWaiting:false,
      clientsClaim:true,
      maximumFileSizeToCacheInBytes:50*1024*1024,
      globPatterns:['**/*.{js,css,html,svg,webmanifest}'],
      navigateFallback:'index.html',
      navigateFallbackDenylist:[/^\\/(?:EA-Nature-Guide\\/)?data\\//,/^\\/(?:EA-Nature-Guide\\/)?phone-test\\.html$/],
      globIgnores:['phone-test.html'],
      runtimeCaching:[
        {urlPattern:/^https:\/\/api\.gbif\.org\//,handler:'NetworkFirst',options:{cacheName:'ea-nature-gbif-api-v' + (process.env.GITHUB_RUN_NUMBER || 'local'),networkTimeoutSeconds:4,expiration:{maxEntries:100,maxAgeSeconds:86400}}},
        {urlPattern:/\.(?:jpg|jpeg|png|webp|ogg|oga|mp3|wav|flac)(?:\?.*)?$/i,handler:'CacheFirst',options:{cacheName:'ea-nature-media-v' + (process.env.GITHUB_RUN_NUMBER || 'local'),expiration:{maxEntries:100,maxAgeSeconds:2592000},cacheableResponse:{statuses:[0,200]}}}
      ]
    }
  })]
});
