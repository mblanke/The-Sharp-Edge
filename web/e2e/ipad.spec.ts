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
  await page.goto('/r/goulash');
  // type.json widths.regular: body 15 → 16 px, lead 17 → 18, title 22 → 24, from 744 px
  await expect(page.locator('.method li').first()).toHaveCSS('font-size', '16px');

  await page.keyboard.press('ControlOrMeta+n');
  await expect(page).toHaveURL(/\/new$/);
});

test('the shopping list flows its aisles into two columns, never splitting one', async ({ page, request }) => {
  // goulash spans several aisles; adding it again only merges quantities
  const added = await request.post('/api/shopping/add', {
    headers: { authorization: 'Bearer e2e-token', 'content-type': 'application/json' },
    data: { slug: 'goulash' }
  });
  expect(added.ok()).toBeTruthy();
  await page.goto('/shopping');

  await expect(page.getByTestId('aisles')).toHaveCSS('column-count', '2');
  const boxes = await page
    .getByTestId('aisle')
    .evaluateAll((els) => els.map((el) => ({ x: el.getBoundingClientRect().x, rects: el.getClientRects().length })));
  expect(boxes.length).toBeGreaterThan(1);
  // an aisle split across columns would report one rect per fragment
  expect(boxes.every((b) => b.rects === 1)).toBeTruthy();
  expect(new Set(boxes.map((b) => Math.round(b.x))).size).toBe(2);
});

test('? lists every shortcut, and g then a letter jumps to a section', async ({ page }) => {
  await page.goto('/plan');
  const sheet = page.getByRole('dialog', { name: 'Keyboard' });
  // the handler exists once the page hydrates; retry the press rather than guess a delay
  await expect(async () => {
    await page.keyboard.press('Shift+?');
    await expect(sheet).toBeVisible({ timeout: 1000 });
  }).toPass();
  await expect(sheet.getByText('find a recipe')).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(sheet).toHaveCount(0);

  await page.keyboard.press('g');
  await page.keyboard.press('s');
  await expect(page).toHaveURL(/\/shopping$/);
  await page.keyboard.press('g');
  await page.keyboard.press('k');
  await expect(page).toHaveURL(/\/kitchen$/);
});

test('shortcuts never fire while typing', async ({ page }) => {
  await page.goto('/');
  const box = page.getByRole('searchbox', { name: 'Search recipes' });
  await box.fill('');
  await box.pressSequentially('gs?');
  await expect(box).toHaveValue('gs?');
  await expect(page).not.toHaveURL(/\/shopping/);
  await expect(page.getByRole('dialog', { name: 'Keyboard' })).toHaveCount(0);
});

test('cook-mode keys stay put while the shortcut sheet is open', async ({ page }) => {
  await page.goto('/r/goulash/cook');
  const sheet = page.getByRole('dialog', { name: 'Keyboard' });
  await expect(async () => {
    await page.keyboard.press('Shift+?');
    await expect(sheet).toBeVisible({ timeout: 1000 });
  }).toPass();
  const before = page.url();
  const step = await page.getByTestId('cook-step').textContent();
  await page.keyboard.press('ArrowRight');
  await page.keyboard.press('i');
  await expect(page.getByTestId('cook-step')).toHaveText(step ?? '');
  await expect(page.getByRole('dialog')).toHaveCount(1);
  await page.keyboard.press('Escape');
  await expect(sheet).toHaveCount(0);
  expect(page.url()).toBe(before);
});
