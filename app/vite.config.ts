import { defineConfig } from 'vite';
import { VitePWA } from 'vite-plugin-pwa';
export default defineConfig({
  base: process.env.GITHUB_ACTIONS ? '/EA-Nature-Guide/' : '/',
  plugins: [VitePWA({
    registerType: 'autoUpdate',
    includeAssets: ['favicon.svg'],
    manifest: { name:'EA Nature Guide', short_name:'Nature Guide', description:'Offline-first East African field guide', theme_color:'#244b37', background_color:'#f6f7f2', display:'standalone', start_url:'./', icons:[{src:'favicon.svg',sizes:'any',type:'image/svg+xml',purpose:'any maskable'}] },
    workbox: { maximumFileSizeToCacheInBytes:50*1024*1024, globPatterns:['**/*.{js,css,html,svg,webmanifest,json}'], navigateFallback:'index.html',
      runtimeCaching:[
        {urlPattern:/^https:\/\/api\.gbif\.org\//,handler:'NetworkFirst',options:{cacheName:'gbif-api',networkTimeoutSeconds:4,expiration:{maxEntries:100,maxAgeSeconds:86400}}},
        {urlPattern:/\/data\/.*\.(json|sqlite)$/,handler:'CacheFirst',options:{cacheName:'nature-data-packs',expiration:{maxEntries:20,maxAgeSeconds:2592000}}}
      ]
    }
  })]
});