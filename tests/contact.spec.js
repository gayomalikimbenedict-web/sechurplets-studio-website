
const { test, expect } = require('@playwright/test');

const API_URL = 'https://contact-api.test';
const API_ENDPOINT = `${API_URL}/api/contact`;
const TEST_TOKEN = 'PLAYWRIGHT_TEST_TOKEN_ONLY';

const VALID_FORM = {
  full_name: 'Test Visitor',
  email: 'visitor@example.com',
  message: 'I would like to inquire about your studio services.'
};

const CORS_HEADERS = {
  'access-control-allow-origin': 'http://127.0.0.1:5500',
  'access-control-allow-methods': 'POST, OPTIONS',
  'access-control-allow-headers': 'Content-Type',
  'access-control-max-age': '600'
};

test.describe('Sechurplets Studio contact form', () => {
  test.beforeEach(async ({ page }) => {
    await page.emulateMedia({ reducedMotion: 'reduce' });
    await page.goto('/', { waitUntil: 'domcontentloaded' });

    // Replace the real Turnstile reset method with a local test stub.
    await page.evaluate(() => {
      window.__turnstileResetCount = 0;
      window.turnstile = {
        reset: () => {
          window.__turnstileResetCount++;
        }
      };
    });
  });

  async function fillValidForm(page) {
    await page.locator('#contact-full-name').fill(VALID_FORM.full_name);
    await page.locator('#contact-email').fill(VALID_FORM.email);
    await page.locator('#contact-message').fill(VALID_FORM.message);
  }

  async function provideTurnstileToken(page) {
    await page.evaluate(token => {
      window.onContactTurnstileSuccess(token);
    }, TEST_TOKEN);
  }

  async function configureApi(page) {
    await page.locator('#contact-form').evaluate((form, url) => {
      form.dataset.apiBase = url;
    }, API_URL);
  }

  async function mockApi(page, responseHandler) {
    await page.route(API_ENDPOINT, async route => {
      if (route.request().method() === 'OPTIONS') {
        await route.fulfill({
          status: 204,
          headers: CORS_HEADERS,
          body: ''
        });
        return;
      }

      await responseHandler(route);
    });
  }

  test('form rejects invalid email addresses without sending a request', async ({ page }) => {
    await page.locator('#contact-full-name').fill(VALID_FORM.full_name);
    await page.locator('#contact-email').fill('invalid-email');
    await page.locator('#contact-message').fill(VALID_FORM.message);

    await configureApi(page);
    await provideTurnstileToken(page);

    let requestCount = 0;

    await page.route(API_ENDPOINT, async route => {
      requestCount++;
      await route.fulfill({ status: 500 });
    });

    await page.locator('#contact-submit').click();

    await expect.poll(async () => {
      return page.locator('#contact-email').evaluate(input => input.validity.valid);
    }).toBe(false);

    expect(requestCount).toBe(0);
  });

  test('form displays an unavailable message when the API URL is blank', async ({ page }) => {
    await fillValidForm(page);
    await provideTurnstileToken(page);

    let requestCount = 0;

    await page.route('**/api/contact', async route => {
      requestCount++;
      await route.fulfill({ status: 500 });
    });

    await page.locator('#contact-submit').click();

    await expect(page.locator('#contact-form-status'))
      .toHaveText('The inquiry form is not available yet. Please try again later.');

    expect(requestCount).toBe(0);
  });

  test('form requires Turnstile verification before submission', async ({ page }) => {
    await fillValidForm(page);
    await configureApi(page);

    let requestCount = 0;

    await page.route(API_ENDPOINT, async route => {
      requestCount++;
      await route.fulfill({ status: 500 });
    });

    await page.locator('#contact-submit').click();

    await expect(page.locator('#contact-form-status'))
      .toHaveText('Please complete the security verification.');

    expect(requestCount).toBe(0);
  });

  test('successful submission sends the correct payload and resets the form', async ({ page }) => {
    await fillValidForm(page);
    await configureApi(page);
    await provideTurnstileToken(page);

    let submittedPayload;

    await mockApi(page, async route => {
      submittedPayload = route.request().postDataJSON();

      await route.fulfill({
        status: 201,
        headers: {
          ...CORS_HEADERS,
          'content-type': 'application/json'
        },
        body: JSON.stringify({
          status: 'received',
          message: 'Your inquiry has been received.',
          delivery: {}
        })
      });
    });

    await page.locator('#contact-submit').click();

    await expect(page.locator('#contact-form-status'))
      .toHaveText('Your inquiry has been received. Thank you for contacting Sechurplets Studio.');

    expect(submittedPayload).toEqual({
      ...VALID_FORM,
      turnstile_token: TEST_TOKEN
    });

    await expect(page.locator('#contact-full-name')).toHaveValue('');
    await expect(page.locator('#contact-email')).toHaveValue('');
    await expect(page.locator('#contact-message')).toHaveValue('');

    await expect(page.locator('#contact-submit')).toBeEnabled();

    const resetCount = await page.evaluate(() => window.__turnstileResetCount);
    expect(resetCount).toBe(1);
  });

  test('HTTP 400 displays the validation and security message', async ({ page }) => {
    await fillValidForm(page);
    await configureApi(page);
    await provideTurnstileToken(page);

    await mockApi(page, async route => {
      await route.fulfill({
        status: 400,
        headers: {
          ...CORS_HEADERS,
          'content-type': 'application/json'
        },
        body: JSON.stringify({
          status: 'error',
          message: 'Invalid request.'
        })
      });
    });

    await page.locator('#contact-submit').click();

    await expect(page.locator('#contact-form-status'))
      .toHaveText('Please check your details and complete the security verification again.');

    const resetCount = await page.evaluate(() => window.__turnstileResetCount);
    expect(resetCount).toBe(1);

    await expect(page.locator('#contact-submit')).toBeEnabled();
  });

  test('HTTP 429 displays the rate-limit message', async ({ page }) => {
    await fillValidForm(page);
    await configureApi(page);
    await provideTurnstileToken(page);

    await mockApi(page, async route => {
      await route.fulfill({
        status: 429,
        headers: {
          ...CORS_HEADERS,
          'content-type': 'application/json'
        },
        body: JSON.stringify({
          status: 'error',
          message: 'Too many requests.'
        })
      });
    });

    await page.locator('#contact-submit').click();

    await expect(page.locator('#contact-form-status'))
      .toHaveText('Too many attempts. Please wait a moment before trying again.');

    const resetCount = await page.evaluate(() => window.__turnstileResetCount);
    expect(resetCount).toBe(1);

    await expect(page.locator('#contact-submit')).toBeEnabled();
  });

  test('network failure displays an uncertain-submission message', async ({ page }) => {
    await fillValidForm(page);
    await configureApi(page);
    await provideTurnstileToken(page);

    await mockApi(page, async route => {
      await route.abort('failed');
    });

    await page.locator('#contact-submit').click();

    await expect(page.locator('#contact-form-status'))
      .toHaveText('We could not confirm your submission. Please try again later.');

    const resetCount = await page.evaluate(() => window.__turnstileResetCount);
    expect(resetCount).toBe(1);

    await expect(page.locator('#contact-submit')).toBeEnabled();
  });
});
