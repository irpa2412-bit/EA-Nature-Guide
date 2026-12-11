import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
const xml = readFileSync(new URL('../android/app/src/main/AndroidManifest.xml', import.meta.url), 'utf8');
assert.match(xml, /android:name="android\.permission\.CAMERA"/);
assert.match(xml, /android:name="android\.permission\.READ_EXTERNAL_STORAGE"\s+android:maxSdkVersion="32"/);
assert.match(xml, /CAMERA_PERMISSION_RATIONALE/);
console.log('Android manifest CAMERA, legacy storage maxSdkVersion and rationale metadata verified.');
