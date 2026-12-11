import { AppLauncher } from '@capacitor/app-launcher';
import { Capacitor, registerPlugin } from '@capacitor/core';
import { Camera, CameraResultType, CameraSource } from '@capacitor/camera';

const AndroidAppSettings = registerPlugin<{ openSettings: () => Promise<void> }>('AppSettings');
const CHOICE_KEY = 'ea-nature-media-consent-v1';
const CAMERA_ERROR_KEY = 'ea-nature-camera-error-v1';

export function mediaConsentSaved(): boolean {
  try { return Boolean(localStorage.getItem(CHOICE_KEY)); } catch { return false; }
}

export function cameraPermissionNotice(): string {
  try {
    const reason = localStorage.getItem(CAMERA_ERROR_KEY);
    if (reason === 'denied') return Capacitor.isNativePlatform()
      ? 'Camera permission is denied. If you chose “Don’t ask again”, open the app’s system settings and allow Camera. Gallery selection remains available.'
      : 'Camera access is blocked. In your browser, open this site’s settings, choose Permissions or Site settings, switch Camera to Allow, then reload the guide. Choose from gallery still works.';
    if (reason) return 'Camera access is blocked or unavailable. In your browser, open this site’s settings, choose Permissions or Site settings, switch Camera to Allow, then reload the guide. Choose from gallery still works.';
  } catch {}
  return '';
}

async function requestCameraAccess(): Promise<void> {
  try {
    if (Capacitor.isNativePlatform()) {
      const current = await Camera.checkPermissions();
      if (current.camera !== 'granted' || current.photos !== 'granted') {
        const requested = await Camera.requestPermissions({ permissions: ['camera', 'photos'] });
        if (requested.camera !== 'granted') {
          try { localStorage.setItem(CAMERA_ERROR_KEY, 'denied'); } catch {}
        } else {
          try { localStorage.removeItem(CAMERA_ERROR_KEY); } catch {}
        }
      }
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia) throw new Error('unsupported');
    const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' } }, audio: false });
    stream.getTracks().forEach(track => track.stop());
    try { localStorage.removeItem(CAMERA_ERROR_KEY); } catch {}
  } catch (error) {
    const name = error instanceof Error ? error.name : 'CameraError';
    try { localStorage.setItem(CAMERA_ERROR_KEY, name === 'NotAllowedError' || name === 'PermissionDeniedError' ? 'denied' : name); } catch {}
  }
}

export function showMediaPermissionScreen(host: HTMLElement, continueToGuide: () => void): boolean {
  if (mediaConsentSaved()) return true;
  host.innerHTML = '<section class="capture-panel media-permission-screen" role="dialog" aria-labelledby="media-permission-title"><h2 id="media-permission-title">Camera and photo access</h2><p>To identify a plant or animal, the guide needs your camera and your photos. Photos stay on your phone; this permission does not upload them. Online identification is separate and sends a photo only if you explicitly approve.</p><p lang="sw">Ili kutambua mmea au mnyama, mwongozo unahitaji kamera yako na picha zako. Ruhusa hii haipakii picha zako mtandaoni. Utambuzi wa mtandaoni hutuma picha tu ukikubali waziwazi.</p><div class="capture-actions"><button id="media-allow" type="button">Allow · Ruhusu</button><button id="media-not-now" type="button">Not now · Sio sasa</button></div></section>';
  host.querySelector('#media-allow')?.addEventListener('click', async () => {
    const button = host.querySelector<HTMLButtonElement>('#media-allow');
    if (button) { button.disabled = true; button.textContent = 'Requesting access…'; }
    await requestCameraAccess();
    try { localStorage.setItem(CHOICE_KEY, 'allow'); } catch {}
    continueToGuide();
  });
  host.querySelector('#media-not-now')?.addEventListener('click', () => {
    try { localStorage.setItem(CHOICE_KEY, 'not-now'); } catch {}
    continueToGuide();
  });
  return false;
}

async function photoToFile(webPath: string, name: string): Promise<File> {
  const response = await fetch(webPath);
  if (!response.ok) throw new Error('Could not read the selected photo');
  const blob = await response.blob();
  return new File([blob], name, { type: blob.type || 'image/jpeg' });
}

export async function takeNativePhoto(): Promise<File> {
  const photo = await Camera.getPhoto({ quality: 90, allowEditing: false, resultType: CameraResultType.Uri, source: CameraSource.Camera });
  if (!photo.webPath) throw new Error('Camera did not return a photo');
  return photoToFile(photo.webPath, 'camera-' + Date.now() + '.jpg');
}

export async function pickNativePhotos(): Promise<File[]> {
  const result = await Camera.pickImages({ quality: 90, limit: 0 });
  return Promise.all(result.photos.filter(photo => Boolean(photo.webPath)).map((photo, index) => photoToFile(photo.webPath!, 'gallery-' + (index + 1) + '-' + Date.now() + '.jpg')));
}

export async function openCameraSystemSettings(): Promise<void> {
  if (Capacitor.getPlatform() === 'android') {
    await AndroidAppSettings.openSettings();
  } else if (Capacitor.getPlatform() === 'ios') {
    await AppLauncher.openUrl({ url: 'app-settings:' });
  }
}

export function showCameraAccessSettings(): void {
  document.querySelector<HTMLElement>('#camera-access-settings')?.remove();
  const panel = document.createElement('section');
  panel.id = 'camera-access-settings';
  panel.className = 'capture-panel media-settings-panel';
  panel.setAttribute('role', 'dialog');
  panel.setAttribute('aria-modal', 'true');
  panel.innerHTML = '<div class="capture-head"><h2>Camera and photo access</h2><button id="media-settings-close" type="button">Close</button></div><p id="media-settings-status">Checking this device’s permission status…</p><div class="capture-actions"><button id="media-ask-again" type="button">Ask again</button><button id="media-open-settings" type="button">Open app settings</button></div><p class="hint">Your guide and species search continue to work if camera access is not allowed. Gallery selection remains available.</p>';
  document.body.append(panel);
  const status = panel.querySelector<HTMLElement>('#media-settings-status');
  const openSettingsButton = panel.querySelector<HTMLButtonElement>('#media-open-settings');
  if (!Capacitor.isNativePlatform() && openSettingsButton) openSettingsButton.hidden = true;
  panel.querySelector('#media-settings-close')?.addEventListener('click', () => panel.remove());
  panel.querySelector('#media-ask-again')?.addEventListener('click', async () => {
    try { localStorage.removeItem(CHOICE_KEY); } catch {}
    await requestCameraAccess();
    if (status) status.textContent = cameraPermissionNotice() || 'Permission request completed. Camera and photo access can be changed in your device settings.';
  });
  panel.querySelector('#media-open-settings')?.addEventListener('click', async () => {
    try { await openCameraSystemSettings(); } catch {}
  });
  void (async () => {
    try {
      if (Capacitor.isNativePlatform()) {
        const p = await Camera.checkPermissions();
        if (status) status.textContent = 'Camera: ' + p.camera + ' · Photos: ' + p.photos;
      } else if (navigator.permissions?.query) {
        const p = await navigator.permissions.query({ name: 'camera' as PermissionName });
        if (status) status.textContent = 'Browser camera permission: ' + p.state + ' · Gallery: available when you choose photos.';
      } else if (status) status.textContent = 'Camera permission status is managed by your browser. Gallery selection is available.';
    } catch { if (status) status.textContent = 'Permission status is managed by your device or browser settings.'; }
  })();
}
