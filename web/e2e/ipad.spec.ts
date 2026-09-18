import { expect, test } from '@playwright/test';

/** The regular-width layouts of docs/design-language.md "Surfaces and widths",
 *  at 1180 × 820 — an 11" iPad in landscape, the counter surface this app is for.
 *  Runs only in the `ipad-landscape` project. */

test('the recipe page lays ingredients and method side by side', async ({ page }) => {
  await page.goto('/r/goulash');

  const body = page.getByTestId('recipe-body');
  await expect(body).toHaveCSS('display', 'grid');

  const ingredients = body.locator('.ingredients');
  const method = body.locator('.method');
  const ing = await ingredients.boundingBox();
  const met = await method.boundingBox();
  if (!ing || !met) throw new Error('both columns must be laid out');

  // side by side, ingredients on the left, and both starting at the same height
  expect(ing.x + ing.width).toBeLessThanOrEqual(met.x + 1);
  expect(Math.abs(ing.y - met.y)).toBeLessThan(8);

  // the ingredient column sticks while the method scrolls
  await expect(ingredients).toHaveCSS('position', 'sticky');

  // the shell widened for it: the two columns are wider than the 680 px measure
  expect(ing.width + met.width).toBeGreaterThan(700);

  // notes sit below both, full width
  const notes = body.locator('.notes');
  if (await notes.count()) {
    const n = await notes.boundingBox();
    expect(n!.y).toBeGreaterThan(ing.y);
  }
});

test('cook mode shows the ingredient panel without the drawer', async ({ page }) => {
  await page.goto('/r/goulash/cook');

  // the panel stands open beside the step…
  const panel = page.getByTestId('cook-ingredients-panel');
  await expect(panel).toBeVisible();
  await expect(panel).toContainText('beef chuck');

  const step = page.getByTestId('cook-step');
  const s = await step.boundingBox();
  const p = await panel.boundingBox();
  if (!s || !p) throw new Error('step and panel must be laid out');
  expect(s.x + s.width).toBeLessThanOrEqual(p.x + 1);

  // …so nothing had to be opened to read them: no drawer, no dialog on screen. (The
  // "list" button stays for a cook who wants the full sheet; it is just not the only
  // way to see an amount any more, which it is below 900 px.)
  await expect(page.getByRole('dialog')).toHaveCount(0);

  // and the step's own amounts are not repeated underneath — the panel says it once
  await expect(page.locator('.cook-step-ingredients')).toBeHidden();
});

test('the regular type scale applies, and ⌘N starts a new recipe', async ({ page }) => {
  await page.goto('/');
  // type.json widths.regular: body 16px from 744 px up
  const size = await page.evaluate(() =>
    getComputedStyle(document.documentElement).getPropertyValue('--text-body').trim()
  );
  expect(size).toBe('16px');

  await page.keyboard.press('ControlOrMeta+n');
  await expect(page).toHaveURL(/\/new$/);
});
