const { test, expect } = require('@playwright/test');

test.describe('Sechurplets Studio website', () => {
  test.beforeEach(async ({ page }) => {
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.goto('/', { waitUntil: 'domcontentloaded' });
  });

  test('homepage loads with the approved studio title and hero', async ({ page }) => {
    await expect(page).toHaveTitle(/Sechurplets Studio/);
    await expect(page.locator('#hero-title')).toContainText('Digital solutions');
    await expect(page.locator('#hero-title')).toContainText('for the way you work.');
    await expect(page.locator('.hero-scene')).toBeVisible();
  });

  test('all primary website sections are present', async ({ page }) => {
    for (const id of ['about', 'services', 'solutions', 'products', 'work', 'process', 'contact']) {
      await expect(page.locator(`#${id}`)).toBeAttached();
    }
  });

  test('all 27 replacement assets are integrated', async ({ page }) => {
    const assets = await page.locator('img[src*="images/generated/"]').count();
    expect(assets).toBe(27);
    const images = page.locator('img[src*="images/generated/"]');
    for (let i = 0; i < await images.count(); i++) {
      const image = images.nth(i);
      await image.scrollIntoViewIfNeeded();
      await expect.poll(() => image.evaluate(img => img.complete && img.naturalWidth > 0), {
        message: `Generated image failed: ${await image.getAttribute('src')}`,
        timeout: 10000
      }).toBeTruthy();
    }
  });

  test('concept showcase clearly identifies mockups as concepts', async ({ page }) => {
    await expect(page.locator('#work')).toContainText('AI-generated concepts');
    await expect(page.locator('.concept-card')).toHaveCount(6);
  });

  test('existing portfolio links are preserved', async ({ page }) => {
    await expect(page.locator('a[href="https://sechurplets-highland-hotel.vercel.app/"]')).toHaveCount(1);
    await expect(page.locator('a[href="https://the-coffee-shop-project.vercel.app/"]')).toHaveCount(1);
    await expect(page.locator('#live-work .live-project')).toHaveCount(2);
  });

  test('mobile navigation opens and closes with Escape', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    const toggle = page.locator('#mobile-menu-toggle');
    const nav = page.locator('#primary-navigation');
    await toggle.click();
    await expect(toggle).toHaveAttribute('aria-expanded', 'true');
    await expect(nav).toHaveClass(/is-open/);
    await page.keyboard.press('Escape');
    await expect(toggle).toHaveAttribute('aria-expanded', 'false');
    await expect(nav).not.toHaveClass(/is-open/);
  });

  test('mobile layout has no horizontal overflow', async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    const dimensions = await page.evaluate(() => ({
      viewport: document.documentElement.clientWidth,
      document: document.documentElement.scrollWidth
    }));
    expect(dimensions.document).toBeLessThanOrEqual(dimensions.viewport);
  });

  test('contact form contains the required fields and security verification', async ({ page }) => {
    const form = page.locator('#contact-form');

    await expect(form).toBeVisible();
    await expect(form.locator('#contact-full-name')).toBeVisible();
    await expect(form.locator('#contact-email')).toBeVisible();
    await expect(form.locator('#contact-message')).toBeVisible();
    await expect(form.locator('.cf-turnstile')).toBeAttached();
    await expect(form.locator('#contact-submit')).toBeVisible();
    await expect(form.locator('#contact-form-status')).toBeAttached();
  });

  test('footer displays current year', async ({ page }) => {
    await expect(page.locator('#copyright-year')).toHaveText(String(new Date().getFullYear()));
  });
});
