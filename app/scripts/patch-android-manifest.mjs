import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { resolve } from 'node:path';

const manifestPath = resolve('android/app/src/main/AndroidManifest.xml');
let xml = readFileSync(manifestPath, 'utf8');
if (!xml.includes('android:name="android.permission.CAMERA"')) {
  xml = xml.replace('<application', '  <uses-permission android:name="android.permission.CAMERA" />\n  <uses-feature android:name="android.hardware.camera" android:required="false" />\n  <application');
}
const legacyPermission = /<uses-permission[^>]*android:name="android\.permission\.READ_EXTERNAL_STORAGE"[^>]*\/>/;
const legacyMatch = xml.match(legacyPermission);
if (!legacyMatch) {
  xml = xml.replace('<application', '  <uses-permission android:name="android.permission.READ_EXTERNAL_STORAGE" android:maxSdkVersion="32" />\n  <application');
} else if (!legacyMatch[0].includes('android:maxSdkVersion="32"')) {
  xml = xml.replace(legacyMatch[0], legacyMatch[0].replace('/>', ' android:maxSdkVersion="32" />'));
}
if (!xml.includes('CAMERA_PERMISSION_RATIONALE')) {
  xml = xml.replace(/(<application\b[^>]*>)/, '$1\n    <meta-data android:name="org.irpa.eanatureguide.CAMERA_PERMISSION_RATIONALE" android:value="Camera access is used only when you choose Take photo or identify a species. Photos are stored on this device." />');
}
writeFileSync(manifestPath, xml);

const javaDir = resolve('android/app/src/main/java/org/irpa/eanatureguide');
mkdirSync(javaDir, { recursive: true });
const pluginPath = resolve(javaDir, 'AppSettingsPlugin.java');
const pluginSource = [
  'package org.irpa.eanatureguide;',
  '',
  'import android.content.Intent;',
  'import android.net.Uri;',
  'import android.provider.Settings;',
  'import com.getcapacitor.Plugin;',
  'import com.getcapacitor.PluginCall;',
  'import com.getcapacitor.PluginMethod;',
  'import com.getcapacitor.annotation.CapacitorPlugin;',
  '',
  '@CapacitorPlugin(name = "AppSettings")',
  'public class AppSettingsPlugin extends Plugin {',
  '    @PluginMethod',
  '    public void openSettings(PluginCall call) {',
  '        try {',
  '            Intent intent = new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS);',
  '            intent.setData(Uri.parse("package:" + getContext().getPackageName()));',
  '            getContext().startActivity(intent);',
  '            call.resolve();',
  '        } catch (Exception error) {',
  '            call.reject("Could not open app settings", error);',
  '        }',
  '    }',
  '}',
  ''
].join('\n');
writeFileSync(pluginPath, pluginSource);

const activityPath = resolve(javaDir, 'MainActivity.java');
let activity = readFileSync(activityPath, 'utf8');
if (!activity.includes('AppSettingsPlugin.class')) {
  activity = activity.replace('import com.getcapacitor.BridgeActivity;', 'import android.os.Bundle;\nimport com.getcapacitor.BridgeActivity;');
  activity = activity.replace(/public class MainActivity extends BridgeActivity\s*\{\s*\}/, 'public class MainActivity extends BridgeActivity {\n    @Override\n    public void onCreate(Bundle savedInstanceState) {\n        registerPlugin(AppSettingsPlugin.class);\n        super.onCreate(savedInstanceState);\n    }\n}');
}
writeFileSync(activityPath, activity);
if (!xml.includes('android.permission.CAMERA') || !xml.includes('android:maxSdkVersion="32"') || !xml.includes('CAMERA_PERMISSION_RATIONALE') || !activity.includes('AppSettingsPlugin.class')) {
  throw new Error('Android manifest or settings plugin patch did not apply');
}
console.log('Android CAMERA, READ_EXTERNAL_STORAGE maxSdkVersion=32, rationale and app-settings bridge verified.');
