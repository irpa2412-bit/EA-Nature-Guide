import { readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';

const manifestPath = resolve('android/app/src/main/AndroidManifest.xml');
let xml = readFileSync(manifestPath, 'utf8');
const permission = 'android.permission.CAMERA';
if (!xml.includes('android:name="' + permission + '"')) {
  xml = xml.replace('<application', '  <uses-permission android:name="android.permission.CAMERA" />\n  <uses-feature android:name="android.hardware.camera" android:required="false" />\n  <application');
}
if (!xml.includes('android.permission.READ_EXTERNAL_STORAGE')) {
  xml = xml.replace('<application', '  <uses-permission android:name="android.permission.READ_EXTERNAL_STORAGE" android:maxSdkVersion="32" />\n  <application');
}
writeFileSync(manifestPath, xml);
if (!xml.includes('android.permission.CAMERA') || !xml.includes('android:maxSdkVersion="32"')) {
  throw new Error('Android manifest permission patch did not apply');
}
console.log('Android camera permission and legacy maxSdkVersion=32 photo permission verified.');
