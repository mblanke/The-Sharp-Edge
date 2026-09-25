import { expect, test } from '@playwright/test';

// A warning that is computed and not shown is the disease this whole phase is about.
// Both of these were live: the cook-mode banner lived only in the standing ingredient
// panel, which is `hidden wide:block`, so every phone, every iPad in portrait and every
// Split View cooked in silence; and the editor's warning sits under the title fields,
// about fourteen hundred pixels above the row that caused it, with nothing on the row.
// (CLAUDE.md §1.)

test('cook mode warns about gluten on a phone, not only on a wide screen', async ({
  page
}, testInfo) => {
  test.skip(testInfo.project.name !== 'iphone', 'this is the narrow layout');

  await page.goto('/r/stirfry/cook');
  await expect(page.getByTestId('cook-step')).toBeVisible();

  const banner = page.getByTestId('cook-narrow-gf-risks');
  await expect(banner).toBeVisible();
  await expect(banner).toContainText(/check the label for gluten/i);
  // The standing panel's copy is the wide layout's, and must stay hidden here.
  await expect(page.getByTestId('cook-gf-risks')).toBeHidden();
  await expect(page.locator('body')).not.toContainText(/is safe|safe to eat/i);
});

test('the editor marks the ingredient row itself, not only the banner', async ({
  page
}, testInfo) => {
  test.skip(testInfo.project.name !== 'ipad', 'edits a recipe; run once');

  await page.goto('/r/stirfry/edit');
  await expect(page.getByTestId('gf-warning')).toBeVisible();

  const markers = page.getByTestId('gf-row-marker');
  await expect(markers.first()).toBeVisible();
  // The marker sits in the same row as the name it is about. Scoped to one row on
  // purpose: this recipe has more than one risky ingredient, and `filter({has})` over
  // every `li` matches them all.
  const row = page.locator('li').filter({ has: markers.first() }).first();
  await expect(row.getByLabel('Name').first()).toHaveValue(
    /soy sauce|tamari|hoisin|oyster|black bean/i
  );
});

// The rules and the shopping list are two tiers on purpose — a broth is fine made from
// scratch and hides wheat once jarred — but the recipe page printed "nothing found"
// over rows its own shopping list flags, and the cook met the disagreement in the shop.
// The goulash is the case: two of the three checkpoints the owner's own reference card
// names are on it.
test('a clean recipe still says what the shopping list will ask about', async ({
  page
}, testInfo) => {
  test.skip(testInfo.project.name !== 'ipad', 'run once');

  await page.goto('/r/goulash');
  await expect(page.getByTestId('gf-checked')).toBeVisible();

  const labels = page.getByTestId('gf-label-checks');
  await expect(labels).toBeVisible();
  await expect(labels).toContainText(/read the label/i);
  await expect(labels).toContainText(/stock|paprika/i);
  await expect(page.locator('body')).not.toContainText(/is safe|safe to eat/i);
});

// The quiet half of the audit lived inside the ingredients gate, so a recipe with no
// ingredient rows and a clean method — a photographed page whose rows all landed in the
// method — printed nothing at all: the same blank as an unaudited recipe. And when there
// is nothing to check, the page says that, never "nothing found" (CLAUDE.md §1).
test('a recipe with no ingredient rows still says what it checked, or that it could not', async ({
  page,
  request
}, testInfo) => {
  test.skip(testInfo.project.name !== 'ipad', 'creates recipes; run once');
  const headers = { authorization: 'Bearer e2e-token', 'content-type': 'application/json' };
  const base = { category: 'Sides', base_yield: 2, yield_word: 'servings', ingredients: [], notes: [] };

  const methodOnly = await request.post('/api/recipes', {
    headers,
    data: { ...base, slug: 'method-only-clean', title: 'Boiled Water',
            steps: [{ text: 'Boil water and add salt.' }, { text: 'Serve warm.' }] }
  });
  expect(methodOnly.ok()).toBeTruthy();
  await page.goto('/r/method-only-clean');
  const checked = page.getByTestId('gf-checked');
  await expect(checked).toBeVisible();
  await expect(checked).toContainText(/0 ingredients · 2 steps · nothing found/i);
  await expect(page.getByTestId('gf-unchecked')).toHaveCount(0);

  const empty = await request.post('/api/recipes', {
    headers,
    data: { ...base, slug: 'title-only', title: 'Just A Title', steps: [] }
  });
  expect(empty.ok()).toBeTruthy();
  await page.goto('/r/title-only');
  await expect(page.getByTestId('gf-unchecked')).toContainText(/nothing to check yet/i);
  await expect(page.getByTestId('gf-checked')).toHaveCount(0);
  await expect(page.locator('body')).not.toContainText(/nothing found/i);
});
