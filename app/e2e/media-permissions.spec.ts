import { test, expect } from '@playwright/test';
const jpeg = Buffer.from('/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAYEBQYFBAYGBQYHBwYIChAKCgkJChQODwwQFxQYGBcUFhYaHSUfGhsjHBYWICwgIyYnKSopGR8tMC0oKSj/2wBDAQcHBwoIChMKChMoGhYaKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCgoKCj/wAARCAACAAIDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd3eHqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDQooor5888/9k=', 'base64');
async function openIdentify(page: import('@playwright/test').Page) {
  await page.goto('./');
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
    { name: 'sample-one.jpg', mimeType: 'image/jpeg', buffer: jpeg },
    { name: 'sample-two.jpg', mimeType: 'image/jpeg', buffer: jpeg }
  ]);
  await expect(page.locator('#capture-previews img')).toHaveCount(2);
  await expect(page.getByRole('button', { name: 'Identify offline from photo' })).toBeVisible();
});
test('a denied browser camera displays site-settings help while gallery remains available', async ({ page, context }) => {
  await context.grantPermissions([]);
  await page.addInitScript(() => { Object.defineProperty(navigator, 'mediaDevices', { configurable: true, value: { getUserMedia: async () => { throw new DOMException('Permission denied', 'NotAllowedError'); } } }); });
  await openIdentify(page);
  await page.getByRole('button', { name: /Allow/i }).click();
  await expect(page.getByText(/Camera access is blocked/i)).toBeVisible();
  await expect(page.getByRole('button', { name: 'Choose from gallery' })).toBeVisible();
});
