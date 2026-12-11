import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';
const manifestPath = resolve('android/app/src/main/AndroidManifest.xml');
let xml = readFileSync(manifestPath, 'utf8');
if (!xml.includes('android:name="android.permission.CAMERA"')) {
  xml = xml.replace('<application', '  <uses-permission android:name="android.permission.CAMERA" />\n  <uses-feature android:name="android.hardware.camera" android:required="false" />\n  <application');
}
if (!xml.includes('android.permission.READ_EXTERNAL_STORAGE')) {
  xml = xml.replace('<application', '  <uses-permission android:name="android.permission.READ_EXTERNAL_STORAGE" android:maxSdkVersion="32" />\n  <application');
}
if (!xml.includes('CAMERA_PERMISSION_RATIONALE')) {
  xml = xml.replace(/(<application\b[^>]*>)/, '$1\n    <meta-data android:name="org.irpa.eanatureguide.CAMERA_PERMISSION_RATIONALE" android:value="Camera access is used only when you choose Take photo or identify a species. Photos are stored on this device." />');
}
writeFileSync(manifestPath, xml);
if (!xml.includes('android.permission.CAMERA') || !xml.includes('android:maxSdkVersion="32"') || !xml.includes('CAMERA_PERMISSION_RATIONALE')) throw new Error('Android manifest permission patch did not apply');
console.log('Android CAMERA, legacy photo permission maxSdkVersion=32 and rationale verified.');
