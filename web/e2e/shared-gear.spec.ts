import { expect, test } from '@playwright/test';

// The whole chain, through the screens a cook actually uses. Cross-contamination has
// five links — the recipe names the gear, the kitchen owns it, the kitchen's copy is
// shared, the gear is a shared-risk kind, and a celiac is at the table — and until
// these pages existed a cook could reach none of the last three. The server computed
// the warning on request and nothing ever requested it (CLAUDE.md §1).
//
// The seeded Thai cucumber salad drains its cucumbers in a colander at step 2.
test('a shared colander warns a celiac household, and a GF-only one does not', async ({
  page
}, testInfo) => {
  test.skip(testInfo.project.name !== 'ipad', 'writes household data; run once');

  // Nobody at the table yet: no warning, and no false alarm either.
  await page.goto('/r/cucumber-salad-thai');
  await expect(page.getByTestId('shared-gear')).toHaveCount(0);
  await expect(page.getByTestId('shared-gear-unknown')).toHaveCount(0);

  // Link 5: a celiac at the table — as a *guest*. The page filtered on household, so
  // a celiac guest was the one person the warning was for and the one it skipped.
  await page.goto('/table');
  const addDiner = page.getByTestId('add-diner');
  await addDiner.getByLabel('Name').fill('Anna');
  await addDiner.getByText('Celiac', { exact: true }).click();
  await addDiner.getByText(/^Guest/).click();
  await addDiner.getByRole('button', { name: 'add' }).click();
  await expect(page.getByTestId('diners')).toContainText('Anna');
  await expect(page.getByTestId('diners')).toContainText(/guest/i);

  // Links 2–4: the kitchen owns a colander, and it is shared.
  await page.goto('/kitchen');
  const addGear = page.getByTestId('add-gear');
  await addGear.getByLabel('Name').fill('colander');
  await addGear.getByRole('button', { name: 'add' }).click();
  await expect(page.getByTestId('gear')).toContainText('colander');

  // It fires, and names the step.
  await page.goto('/r/cucumber-salad-thai');
  const warning = page.getByTestId('shared-gear');
  await expect(warning).toBeVisible();
  await expect(warning).toContainText(/step 2 colander/i);
  await expect(page.locator('body')).not.toContainText(/is safe|safe to eat/i);

  // Mark the colander GF-only and the warning goes — the check is not just a banner
  // that says "colander" whenever a colander exists.
  await page.goto('/kitchen');
  await page.getByTestId('dedicate-colander').click();
  await expect(page.getByTestId('dedicate-colander')).toHaveText(/GF only/i);
  await page.goto('/r/cucumber-salad-thai');
  await expect(page.getByTestId('shared-gear')).toHaveCount(0);

  // Leave the shared server as we found it: every other spec reads these pages.
  await page.goto('/kitchen');
  await page.getByRole('button', { name: 'Remove colander' }).click();
  await expect(page.getByTestId('gear')).not.toContainText('colander');
  await page.goto('/table');
  await page.getByRole('button', { name: 'Remove Anna' }).click();
  await expect(page.getByTestId('diners')).not.toContainText('Anna');
});
