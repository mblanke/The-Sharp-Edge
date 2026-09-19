import { expect, test } from '@playwright/test';

// The audit read ingredient rows and nothing else. A recipe that dredges the beef in
// flour, thickens with a roux or finishes with a splash of soy sauce — all of them
// written in the method, where a cook writes what happens rather than what to buy — had
// a clean ingredient list, and the page printed "nothing found" over it. A gluten-free
// ingredient list is not a gluten-free dish (CLAUDE.md §1).
test('gluten named only in the method reaches the page, and stops the all-clear', async ({
  page,
  request
}, testInfo) => {
  test.skip(testInfo.project.name !== 'ipad', 'creates a recipe; run once');

  const created = await request.post('/api/recipes', {
    headers: { authorization: 'Bearer e2e-token', 'content-type': 'application/json' },
    data: {
      slug: 'method-gluten',
      title: 'Braise With A Dredge',
      category: 'Entrées',
      base_yield: 4,
      yield_word: 'servings',
      ingredients: [
        { amount: 900, unit: 'g', name: 'beef chuck' },
        { amount: 2, unit: '', name: 'onions' }
      ],
      steps: [
        { text: 'Dredge the beef in flour and brown it.' },
        { text: 'Simmer for two hours.' }
      ],
      notes: []
    }
  });
  expect(created.ok()).toBeTruthy();

  await page.goto('/r/method-gluten');

  // The ingredient list genuinely is clean, so the ingredient banner stays quiet…
  await expect(page.getByTestId('gf-risks')).toHaveCount(0);
  // …the method banner is what has to speak…
  const method = page.getByTestId('gf-method-risks');
  await expect(method).toBeVisible();
  await expect(method).toContainText(/step 1/i);
  // …and the all-clear must not appear beside it.
  await expect(page.getByTestId('gf-checked')).toHaveCount(0);
  await expect(page.locator('body')).not.toContainText(/is safe|safe to eat/i);
});
