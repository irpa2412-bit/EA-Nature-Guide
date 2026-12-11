import { test, expect } from '@playwright/test';
const gif = Buffer.from('R0lGODdhAQABAIEAAHigWgAAAAAAAAAAACwAAAAAAQABAAAIBAABBAQAOw==', 'base64');
async function openIdentify(page: import('@playwright/test').Page) {
  await page.goto('./');
  const continueButton = page.getByRole('button', { name: 'Continue in browser' });
  if (await continueButton.isVisible().catch(() => false)) await continueButton.click();
  await page.getByRole('button', { name: /Identify a species/i }).click();
}
test('permission screen appears once and Not now leaves catalogue search working', async ({ page, context }) => {
  await context.grantPermissions(['camera']);
  await page.addInitScript(() => { Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: async () => ({ getTracks: () => [{ stop() {} }] }) } }); });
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
  await page.addInitScript(() => { Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: async () => ({ getTracks: () => [{ stop() {} }] }) } }); });
  await openIdentify(page);
  await page.getByRole('button', { name: /Allow/i }).click();
  await page.getByRole('button', { name: 'Choose from gallery' }).click();
  await page.locator('#photo-input').setInputFiles([
    { name: 'sample-one.gif', mimeType: 'image/gif', buffer: gif },
    { name: 'sample-two.gif', mimeType: 'image/gif', buffer: gif }
  ]);
  await expect(page.locator('#capture-previews img')).toHaveCount(2);
  await expect(page.getByRole('button', { name: 'Identify offline from photo' })).toBeVisible();
});
test('a denied browser camera displays site-settings help while gallery remains available', async ({ page, context }) => {
  const cdp = await context.newCDPSession(page);
  await cdp.send('Browser.setPermission', { permission: { name: 'camera' }, setting: 'denied', origin: 'http://127.0.0.1:4173' });
  await page.addInitScript(() => { Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: async () => { throw new DOMException('Permission denied', 'NotAllowedError'); } } }); });
  await openIdentify(page);
  await page.getByRole('button', { name: /Allow/i }).click();
  await expect(page.getByText(/Camera access is blocked/i)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Choose from gallery' })).toBeVisible();
});
