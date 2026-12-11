import { Capacitor } from '@capacitor/core';
import { Camera } from '@capacitor/camera';
declare const __APP_BUILD__: string;

const APP_VERSION = '0.1.0';
const BUILD = __APP_BUILD__;
const CACHE_PREFIX = 'ea-nature-guide-v' + BUILD;
const recentErrors: string[] = [];
function recordError(value: unknown) {
  const message = value instanceof Error ? value.name + ': ' + value.message : String(value);
  recentErrors.push(new Date().toISOString() + ' ' + message);
  if (recentErrors.length > 20) recentErrors.splice(0, recentErrors.length - 20);
}
window.addEventListener('error', event => recordError(event.error || event.message));
window.addEventListener('unhandledrejection', event => recordError(event.reason));
function describeError(error: unknown) { return error instanceof Error ? error.name + ': ' + error.message : String(error); }
async function diagnosticSnapshot() {
  let permissionState = 'unavailable';
  try {
    if (Capacitor.isNativePlatform()) permissionState = (await Camera.checkPermissions()).camera;
    else if (navigator.permissions?.query) permissionState = (await navigator.permissions.query({name:'camera' as PermissionName})).state;
  } catch (error) { permissionState = 'error: ' + describeError(error); }
  let checkPermissions = 'not run';
  let cameraPlugin = false;
  try { cameraPlugin = Capacitor.isPluginAvailable('Camera') || Boolean(Camera && typeof Camera.checkPermissions === 'function'); if (cameraPlugin) checkPermissions = JSON.stringify(await Camera.checkPermissions()); }
  catch (error) { checkPermissions = describeError(error); }
  const cachesFound = await caches.keys().catch(() => []);
  return [
    'App version: ' + APP_VERSION, 'Build: ' + BUILD,
    'Runtime: ' + (Capacitor.isNativePlatform() ? 'Android/iOS native (' + Capacitor.getPlatform() + ')' : 'Browser/PWA'),
    'Service worker cache version: ' + CACHE_PREFIX,
    'Cache storage keys: ' + (cachesFound.join(', ') || '(none)'),
    'User agent: ' + navigator.userAgent,
    'Camera permission state: ' + permissionState,
    'Capacitor Camera plugin exists: ' + cameraPlugin,
    'Camera.checkPermissions(): ' + checkPermissions,
    'Last 20 errors:\n' + (recentErrors.slice(-20).join('\n') || '(none recorded)')
  ].join('\n');
}
function installDiagnosticsButton() {
  const settingsPanel = document.querySelector<HTMLElement>('#camera-access-settings');
  const settingsActions = settingsPanel?.querySelector<HTMLElement>('.capture-actions');
  if (settingsActions && !settingsActions.querySelector('#settings-diagnostics-button')) {
    const settingsButton = document.createElement('button');
    settingsButton.id = 'settings-diagnostics-button'; settingsButton.type = 'button'; settingsButton.textContent = 'Diagnostics';
    settingsButton.addEventListener('click', () => { void showDiagnostics(); });
    settingsActions.append(settingsButton);
  }
  const toolbar = document.querySelector<HTMLElement>('.toolbar');
  if (!toolbar || toolbar.querySelector('#diagnostics-button')) return;
  const button = document.createElement('button');
  button.id = 'diagnostics-button'; button.type = 'button'; button.textContent = 'Diagnostics';
  button.addEventListener('click', () => { void showDiagnostics(); });
  toolbar.append(button);
}
async function showDiagnostics() {
  document.querySelector('#device-diagnostics')?.remove();
  const panel = document.createElement('section'); panel.id = 'device-diagnostics'; panel.className = 'capture-panel';
  panel.innerHTML = '<div class="capture-head"><h2>Device diagnostics</h2><button type="button" id="diagnostics-close">Close</button></div><pre id="diagnostics-output" style="white-space:pre-wrap;overflow-wrap:anywhere"></pre><button type="button" id="diagnostics-copy">Copy to clipboard</button><p id="diagnostics-copy-status" role="status"></p>';
  const host = document.querySelector('main') || document.body; host.prepend(panel);
  panel.querySelector('#diagnostics-close')?.addEventListener('click',()=>panel.remove());
  const output = panel.querySelector<HTMLElement>('#diagnostics-output')!;
  output.textContent = await diagnosticSnapshot();
  panel.querySelector('#diagnostics-copy')?.addEventListener('click',async()=>{
    try { await navigator.clipboard.writeText(output.textContent || ''); panel.querySelector('#diagnostics-copy-status')!.textContent='Copied.'; }
    catch(error) { panel.querySelector('#diagnostics-copy-status')!.textContent='Copy failed: '+describeError(error); }
  });
}
const observer = new MutationObserver(installDiagnosticsButton);
observer.observe(document.documentElement,{childList:true,subtree:true});
installDiagnosticsButton();
async function cleanOldRuntimeCaches() {
  const current = ['ea-nature-gbif-api-v' + BUILD, 'ea-nature-media-v' + BUILD];
  const names = await caches.keys();
  await Promise.all(names.filter(name =>
    (name.startsWith('ea-nature-gbif-api-v') || name.startsWith('ea-nature-media-v')) && !current.includes(name)
  ).map(name => caches.delete(name)));
}
async function watchForServiceWorkerUpdate() {
  if (!('serviceWorker' in navigator)) return;
  const registration = await navigator.serviceWorker.getRegistration().catch(() => undefined);
  if (!registration) return;
  const showUpdate = () => {
    if (document.querySelector('#update-available')) return;
    const banner=document.createElement('aside'); banner.id='update-available'; banner.textContent='New version available - tap to update';
    Object.assign(banner.style,{position:'fixed',zIndex:'9999',left:'1rem',right:'1rem',bottom:'1rem',padding:'1rem',borderRadius:'1rem',background:'#244b37',color:'#fff',fontWeight:'700',textAlign:'center',boxShadow:'0 4px 20px #0004',cursor:'pointer'});
    banner.addEventListener('click',()=>{
      const waiting = registration.waiting;
      if (!waiting) return;
      navigator.serviceWorker.addEventListener('controllerchange',()=>location.reload(),{once:true});
      waiting.postMessage({type:'SKIP_WAITING'});
    });
    document.body.append(banner);
  };
  if (registration.waiting && navigator.serviceWorker.controller) showUpdate();
  registration.addEventListener('updatefound',()=>{
    const installing=registration.installing;
    installing?.addEventListener('statechange',()=>{
      if (installing.state==='installed' && navigator.serviceWorker.controller) showUpdate();
    });
  });
}
void cleanOldRuntimeCaches().catch(recordError);
void watchForServiceWorkerUpdate().catch(recordError);
