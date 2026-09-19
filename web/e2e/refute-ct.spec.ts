import { expect, test } from '@playwright/test';

test('refute: cook-together gluten signal', async ({ page }) => {
  await page.goto('/cook-together?slugs=pancakes,goulash');
  const timeline = page.getByTestId('timeline');
  await expect(timeline).toBeVisible();
  const body = await page.locator('body').innerText();
  console.log('=== BODY START ===');
  console.log(body);
  console.log('=== BODY END ===');
  console.log('HAS gluten word:', /gluten/i.test(body));
  console.log('HAS flour step:', /flour/i.test(body));
  const html = await page.content();
  console.log('HAS gf marker:', /gf-risk|cook-gf|check the label|>gf</i.test(html));
});
