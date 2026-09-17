import { expect, test } from '@playwright/test';

test('evening kitchen mode toggles and persists', async ({ page }) => {
  await page.goto('/');
  const html = page.locator('html');
  await expect(html).not.toHaveAttribute('data-theme', 'dark');

  await page.getByRole('button', { name: /evening kitchen/ }).click();
  await expect(html).toHaveAttribute('data-theme', 'dark');

  // survives a reload via localStorage
  await page.reload();
  await expect(html).toHaveAttribute('data-theme', 'dark');

  await page.getByRole('button', { name: /daylight/ }).click();
  await expect(html).not.toHaveAttribute('data-theme', 'dark');
});

test.describe('with the device in dark mode', () => {
  test.use({ colorScheme: 'dark' });

  test('follows the device before any choice is stored', async ({ page }) => {
    await page.goto('/');
    const html = page.locator('html');
    // painted by the inline script in app.html, before the bundle runs
    await expect(html).toHaveAttribute('data-theme', 'dark');
    await expect(page.getByRole('button', { name: /daylight/ })).toBeVisible();
  });

  test('settings: a stored choice wins, "follow the device" gives it back', async ({ page }) => {
    await page.goto('/settings');
    const html = page.locator('html');
    await expect(html).toHaveAttribute('data-theme', 'dark');
    await expect(page.getByTestId('theme-system')).toHaveAttribute('aria-pressed', 'true');

    await page.getByTestId('theme-light').click();
    await expect(html).not.toHaveAttribute('data-theme', 'dark');
    await page.reload();
    await expect(html).not.toHaveAttribute('data-theme', 'dark');
    await expect(page.getByTestId('theme-light')).toHaveAttribute('aria-pressed', 'true');

    await page.getByTestId('theme-system').click();
    await expect(html).toHaveAttribute('data-theme', 'dark');
    await page.reload();
    await expect(html).toHaveAttribute('data-theme', 'dark');

    await page.getByTestId('theme-dark').click();
    await expect(html).toHaveAttribute('data-theme', 'dark');
  });

  test('the header toggle reflects a change made in settings', async ({ page }) => {
    await page.goto('/settings');
    // the settings pills are also named "daylight" / "evening kitchen": scope to the header
    const toggle = page.locator('header').getByRole('button', { name: /daylight|evening kitchen/ });
    await expect(toggle).toHaveAttribute('aria-label', /daylight/);
    await page.getByTestId('theme-light').click();
    await expect(toggle).toHaveAttribute('aria-label', /evening kitchen/);
    await page.getByTestId('theme-dark').click();
    await expect(toggle).toHaveAttribute('aria-label', /daylight/);
  });
});

test('recipe rows use dotted leaders with mono amounts', async ({ page }) => {
  await page.goto('/r/goulash');
  const beefRow = page.locator('li', { hasText: 'beef chuck' });
  await expect(beefRow.locator('.leader-dots')).toBeVisible();
  await expect(beefRow.locator('.qty')).toHaveText(/^2 lb/);
});
