const { test, expect } = require('@playwright/test');

test.describe('Sechurplets Studio Website', () => {

    test.beforeEach(async ({ page }) => {
        await page.goto('/');
    });

    test('homepage loads with correct title', async ({ page }) => {
        await expect(page).toHaveTitle(/Sechurplets Studio/);
        await expect(page.locator('body')).toBeVisible();
    });

    test('all main sections are present', async ({ page }) => {
        for (const selector of [
            '#about', '#services', '#products',
            '#portfolio', '#approach', '#contact'
        ]) {
            await expect(page.locator(selector)).toBeAttached();
        }
    });

    test('brand navigation is visible', async ({ page }) => {
        await expect(page.locator('.brand-lockup').first()).toBeVisible();
    });

    test('all local images load successfully', async ({ page }) => {
        const images = page.locator('img');
        const count = await images.count();

        expect(count).toBeGreaterThan(0);

        for (let i = 0; i < count; i++) {
            const image = images.nth(i);
            await image.scrollIntoViewIfNeeded();

            await expect.poll(async () => {
                return image.evaluate((img) =>
                    img.complete && img.naturalWidth > 0
                );
            }, {
                message: `Image failed to load: ${await image.getAttribute('src')}`,
                timeout: 10000
            }).toBeTruthy();
        }
    });

    test('hero slider advances to the next slide', async ({ page }) => {
        await page.emulateMedia({ reducedMotion: 'reduce' });
        await page.reload();

        await page.locator('[data-slide="0"]').click();
        await page.locator('#hero-next').click();

        await expect(page.locator('#hero-current')).toHaveText('02');
        await expect(page.locator('#hero-eyebrow')).toContainText('PEOPLE FIRST');
    });

    test('hero preview buttons select the corresponding slide', async ({ page }) => {
        await page.emulateMedia({ reducedMotion: 'reduce' });
        await page.reload();

        await page.locator('[data-slide="2"]').click();

        await expect(page.locator('#hero-current')).toHaveText('03');
        await expect(page.locator('#hero-eyebrow')).toContainText('CUSTOM SOFTWARE');
    });

    test('portfolio projects are displayed', async ({ page }) => {
        await expect(page.locator('.project-card')).toHaveCount(2);
    });

    test('footer displays current year', async ({ page }) => {
        await expect(page.locator('#copyright-year')).toHaveText(
            String(new Date().getFullYear())
        );
    });

    test('mobile navigation opens and closes', async ({ page, isMobile }) => {
        test.skip(!isMobile, 'Mobile-specific test');

        const toggle = page.locator('#mobile-menu-toggle');
        const navigation = page.locator('#primary-navigation');

        await toggle.click();

        await expect(toggle).toHaveAttribute('aria-expanded', 'true');
        await expect(navigation).toHaveClass(/is-open/);

        await page.keyboard.press('Escape');

        await expect(toggle).toHaveAttribute('aria-expanded', 'false');
        await expect(navigation).not.toHaveClass(/is-open/);
    });

    test('page has no horizontal overflow on mobile', async ({ page, isMobile }) => {
        test.skip(!isMobile, 'Mobile-specific test');

        const dimensions = await page.evaluate(() => ({
            viewport: document.documentElement.clientWidth,
            document: document.documentElement.scrollWidth
        }));

        expect(dimensions.document).toBeLessThanOrEqual(dimensions.viewport);
    });

});
