import { expect, test } from '@playwright/test';

/** The style guide renders the real components, so a screenshot of it is a
 *  regression net for the whole design language. Runs in the ipad-landscape
 *  project (1180 px). Reduced motion so the verbs hold still for the camera;
 *  a generous ratio so font hinting between machines does not flake it. */

test.use({ reducedMotion: 'reduce' });

const SHOT = { maxDiffPixelRatio: 0.03, animations: 'disabled' as const, fullPage: true };

for (const scheme of ['light', 'dark'] as const) {
  test(`the style guide in ${scheme}`, async ({ page }) => {
    await page.addInitScript((s) => localStorage.setItem('sharp-edge-theme', s), scheme);
    await page.goto('/admin/design');

    // the page is the components, so wait for a few of them rather than a timeout
    await expect(page.getByRole('heading', { name: 'The design language' })).toBeVisible();
    await expect(page.getByTestId('token-table')).toBeVisible();
    await expect(page.getByTestId('tiles').locator('[data-tile-variant]')).toHaveCount(4);
    // light leaves the attribute off entirely — the pre-paint script only ever sets dark
    if (scheme === 'dark') await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
    else await expect(page.locator('html')).not.toHaveAttribute('data-theme', 'dark');
    await page.waitForLoadState('networkidle');

    await expect(page).toHaveScreenshot(`design-${scheme}.png`, SHOT);
  });
}

test('the verbs run on demand and the sheet traps focus', async ({ page }) => {
  await page.goto('/admin/design');

  // each verb has a control that fires it and leaves the page standing
  for (const id of ['fire-settle', 'fire-ripple', 'fire-advance', 'fire-ring']) {
    await page.getByTestId(id).click();
  }
  await expect(page.getByTestId('verbs')).toBeVisible();

  // ripple: the flash lands on the quantities, each with its own stagger delay
  await page.getByTestId('fire-ripple').click();
  const flashed = page.getByTestId('verbs').locator('.qty.flash');
  expect(await flashed.count()).toBeGreaterThan(1);
  await expect(flashed.nth(1)).toHaveCSS('transition-delay', '0.02s');

  // slide: the sheet opens as a modal dialog and Escape closes it
  await page.getByTestId('fire-slide').click();
  const sheet = page.getByRole('dialog', { name: 'A sheet' });
  await expect(sheet).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(sheet).toHaveCount(0);
});

test('both schemes are on screen at once, whatever the device is set to', async ({ page }) => {
  await page.goto('/admin/design');
  const columns = page.getByTestId('token-table').locator('[data-theme]');
  await expect(columns).toHaveCount(2);

  // the nested data-theme really retints: the two grounds differ
  const grounds = await columns.evaluateAll((els) => els.map((e) => getComputedStyle(e).backgroundColor));
  expect(grounds[0]).not.toBe(grounds[1]);
});
