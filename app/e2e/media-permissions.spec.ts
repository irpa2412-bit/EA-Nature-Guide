import { test, expect } from '@playwright/test';

const jpeg = Buffer.from('/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAP//////////////////////////////////////////////////////////////////////////////////////2wBDAf//////////////////////////////////////////////////////////////////////////////////////wAARCAABAAEDASIAAhEBAxEB/8QAFQABAQAAAAAAAAAAAAAAAAAAAAX/xAAUEAEAAAAAAAAAAAAAAAAAAAAA/9oADAMBAAIQAxAAAAF//8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABBQJ//8QAFBEBAAAAAAAAAAAAAAAAAAAAAP/aAAgBAwEBPwF//8QAFBEBAAAAAAAAAAAAAAAAAAAAAP/aAAgBAgEBPwF//8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQAGPwJ//8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABPyF//9oADAMBAAIAAwAAABAf/8QAFBEBAAAAAAAAAAAAAAAAAAAAAP/aAAgBAwEBPxB//8QAFBEBAAAAAAAAAAAAAAAAAAAAAP/aAAgBAgEBPxB//8QAFBABAAAAAAAAAAAAAAAAAAAAAP/aAAgBAQABPxB//9k=', 'base64');

async function openIdentify(page: import('@playwright/test').Page) {
  await page.goto('/');
  await page.getByRole('button', { name: /Identify a species/i }).click();
}

test('permission screen appears once and Not now leaves catalogue search working', async ({ page, context }) => {
  await context.grantPermissions(['camera']);
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: async () => ({ getTracks: () => [{ stop() {} }] }) } });
  });
  await openIdentify(page);
  await expect(page.getByText(/To identify a plant or animal/i)).toBeVisible();
  await page.getByRole('button', { name: /Not now/i }).click();
  await expect(page.getByRole('button', { name: 'Take photo' })).toBeVisible();
  await page.getByRole('button', { name: 'Close' }).click();
  await page.getByRole('button', { name: /Identify a species/i }).click();
  await expect(page.getByText(/To identify a plant or animal/i)).toHaveCount(0);
  await page.locator('#species-search').fill('lion');
  await expect(page.locator('#count')).not.toHaveText('Loading…');
});

test('gallery accepts two photos and both enter the identification flow', async ({ page, context }) => {
  await context.grantPermissions(['camera']);
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: async () => ({ getTracks: () => [{ stop() {} }] }) } });
  });
  await openIdentify(page);
  await page.getByRole('button', { name: /Allow/i }).click();
  await page.getByRole('button', { name: 'Choose from gallery' }).click();
  await page.locator('#photo-input').setInputFiles([
    { name: 'sample-one.jpg', mimeType: 'image/jpeg', buffer: jpeg },
    { name: 'sample-two.jpg', mimeType: 'image/jpeg', buffer: jpeg }
  ]);
  await expect(page.locator('#capture-previews img')).toHaveCount(2);
  await expect(page.getByRole('button', { name: 'Identify offline from photo' })).toBeVisible();
});

test('a denied browser camera displays site-settings help while gallery remains available', async ({ page, context }) => {
  await context.grantPermissions([]);
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: async () => { throw new DOMException('Permission denied', 'NotAllowedError'); } } });
  });
  await openIdentify(page);
  await page.getByRole('button', { name: /Allow/i }).click();
  await expect(page.getByText(/Camera access is blocked/i)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Choose from gallery' })).toBeVisible();
});

test('generated Android manifest requests CAMERA', async () => {
  const { readFileSync } = await import('node:fs');
  const manifest = readFileSync(new URL('../android/app/src/main/AndroidManifest.xml', import.meta.url), 'utf8');
  expect(manifest).toContain('android.permission.CAMERA');
});
