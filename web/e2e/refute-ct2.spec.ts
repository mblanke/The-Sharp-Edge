import { expect, test } from '@playwright/test';

test('A/B: same recipe, two cook screens', async ({ page }) => {
  await page.goto('/r/stirfry/cook');
  await page.waitForTimeout(500);
  const solo = await page.locator('body').innerText();
  console.log('SOLO has "check the label for gluten":', /check the label for gluten/i.test(solo));
  console.log('SOLO snippet:', (solo.match(/check the label for gluten[^\n]*/i) ?? ['none'])[0]);

  await page.goto('/cook-together?slugs=stirfry,goulash');
  await expect(page.getByTestId('timeline')).toBeVisible();
  const tog = await page.locator('body').innerText();
  console.log('TOGETHER has "check the label":', /check the label/i.test(tog));
  console.log('TOGETHER has "gf?":', /gf\?/i.test(tog));
  console.log('TOGETHER hoisin/soy in steps:', /hoisin|soy sauce/i.test(tog));
});
