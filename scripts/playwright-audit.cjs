const { chromium } = require("D:/VS Code Projects/Sechurplets Highland Hotel/node_modules/playwright");
const fs = require("fs");

const BASE_URL = "http://127.0.0.1:4321";
const results = [];
const consoleErrors = [];
const pageErrors = [];
const failedRequests = [];

function check(name, passed, details = "") {
  results.push({ name, passed });
  console.log(`${passed ? "PASS" : "FAIL"}: ${name}${details ? " — " + details : ""}`);
}

async function main() {
  const browser = await chromium.launch({ headless: true });

  try {
    const page = await browser.newPage({
      viewport: { width: 1440, height: 900 }
    });

    page.on("console", message => {
      if (message.type() === "error") consoleErrors.push(message.text());
    });

    page.on("pageerror", error => pageErrors.push(error.message));

    page.on("requestfailed", request => {
      failedRequests.push({
        url: request.url(),
        error: request.failure()?.errorText
      });
    });

    // Skip the introductory animation during functional testing.
    await page.addInitScript(() => {
      sessionStorage.setItem("sechurplets-logo-intro-played", "true");
    });

    console.log("\n=== DESKTOP WEBSITE TESTS ===");

    const response = await page.goto(BASE_URL, {
      waitUntil: "domcontentloaded",
      timeout: 30000
    });

    check("Homepage responds successfully", !!response && response.ok(),
      response ? `HTTP ${response.status()}` : "No response");

    await page.locator("[data-hero-slider]").waitFor({ state: "visible" });

    check("Hero slider is visible",
      await page.locator("[data-hero-slider]").isVisible());

    check("Hero heading is visible",
      await page.locator("[data-hero-heading]").isVisible());

    check("Hero CTA is visible",
      await page.locator("[data-hero-cta]").isVisible());

    check("Five slides are configured",
      (await page.locator("[data-hero-total]").textContent()).trim() === "05");

    check("Three preview cards are rendered",
      await page.locator(".hero-preview-card").count() === 3);

    const initialImage = await page.locator("[data-hero-background]").evaluate(
      img => ({ loaded: img.complete && img.naturalWidth > 0, width: img.naturalWidth })
    );

    check("Initial hero background image loads",
      initialImage.loaded, `Natural width: ${initialImage.width}`);

    const sections = ["about", "services", "products", "approach", "contact"];

    for (const id of sections) {
      check(`Homepage section #${id} exists`,
        await page.locator(`#${id}`).count() > 0);
    }

    // Verify that the hero is pinned during its scroll sequence.
    const hero = page.locator("[data-hero-slider]");
    const isPinned = await hero.evaluate(
      el => el.parentElement?.classList.contains("pin-spacer")
    );

    check("Hero creates a ScrollTrigger pin spacer", isPinned);

    // Scroll forward: slide 01 -> 02.
    await page.mouse.wheel(0, 900);

    await page.waitForFunction(
      () => document.querySelector("[data-hero-current]")?.textContent.trim() === "02",
      { timeout: 12000 }
    );

    check("Scrolling forward advances to slide 02", true);

    // Scroll forward again: slide 02 -> 03.
    await page.mouse.wheel(0, 900);

    await page.waitForFunction(
      () => document.querySelector("[data-hero-current]")?.textContent.trim() === "03",
      { timeout: 12000 }
    );

    check("Second scroll advances to slide 03", true);

    // Reverse scroll: slide 03 -> 02.
    await page.mouse.wheel(0, -900);

    await page.waitForFunction(
      () => document.querySelector("[data-hero-current]")?.textContent.trim() === "02",
      { timeout: 12000 }
    );

    check("Reverse scrolling returns to slide 02", true);

    // Test manual Next and Previous controls.
    await page.locator("[data-hero-next]").click();

    await page.waitForFunction(
      () => document.querySelector("[data-hero-current]")?.textContent.trim() === "03",
      { timeout: 7000 }
    );

    check("Next button advances to slide 03", true);

    await page.locator("[data-hero-previous]").click();

    await page.waitForFunction(
      () => document.querySelector("[data-hero-current]")?.textContent.trim() === "02",
      { timeout: 7000 }
    );

    check("Previous button returns to slide 02", true);

    // Test preview-card selection.
    const preview = page.locator(".hero-preview-card").first();
    const previewLabel = await preview.getAttribute("aria-label");

    await preview.click();

    await page.waitForFunction(
      () => document.querySelector("[data-hero-current]")?.textContent.trim() === "03",
      { timeout: 7000 }
    );

    check("Preview card selects slide 03", true, previewLabel || "");

    // Scroll to the end of the pinned sequence.
    await page.evaluate(() => {
      const heroElement = document.querySelector("[data-hero-slider]");
      const heroTop = heroElement.getBoundingClientRect().top + window.scrollY;

      window.scrollTo(
        0,
        heroTop + window.innerHeight * 4 + 500
      );
    });

    await page.waitForFunction(
      () => document.querySelector("[data-hero-current]")?.textContent.trim() === "05",
      { timeout: 12000 }
    );

    check("Scrolling through the sequence reaches slide 05", true);

    // Move to the Introduction section using normal page scrolling.
    await page.evaluate(() => {
      const about = document.querySelector("#about");
      const aboutTop = about.getBoundingClientRect().top + window.scrollY;

      window.scrollTo(0, aboutTop - 100);
    });

    await page.waitForFunction(() => {
      const about = document.querySelector("#about");
      const rect = about.getBoundingClientRect();

      return rect.top < window.innerHeight && rect.bottom > 0;
    }, { timeout: 10000 });

    check("Normal page scrolling resumes after the final slide", true);
    // Return to the top before mobile testing.
    await page.evaluate(() => window.scrollTo(0, 0));

    await page.waitForFunction(
      () => document.querySelector("[data-hero-current]")?.textContent.trim() === "01",
      { timeout: 12000 }
    );

    await page.waitForTimeout(500);
    await page.screenshot({
      path: "test-results/desktop-homepage.png",
      fullPage: true
    });

    console.log("\n=== MOBILE RESPONSIVENESS TESTS ===");

    await page.setViewportSize({ width: 390, height: 844 });
    await page.waitForTimeout(500);

    check("Hero remains visible on mobile",
      await page.locator("[data-hero-slider]").isVisible());

    check("Mobile heading remains visible",
      await page.locator("[data-hero-heading]").isVisible());

    const dimensions = await page.evaluate(() => ({
      viewport: document.documentElement.clientWidth,
      page: document.documentElement.scrollWidth,
      hero: document.querySelector("[data-hero-slider]").getBoundingClientRect().width
    }));

    check("No horizontal page overflow on mobile",
      dimensions.page <= dimensions.viewport + 1,
      `Viewport: ${dimensions.viewport}px, page: ${dimensions.page}px`);

    await page.screenshot({
      path: "test-results/mobile-homepage.png",
      fullPage: true
    });

    console.log("\n=== BROWSER DIAGNOSTICS ===");

    check("No uncaught JavaScript errors",
      pageErrors.length === 0,
      pageErrors.join(" | ") || "None");

    check("No browser console errors",
      consoleErrors.length === 0,
      consoleErrors.join(" | ") || "None");

    console.log("\nFailed network requests:");
    console.log(JSON.stringify(failedRequests, null, 2));

    console.log("\n=== FINAL TEST SUMMARY ===");

    const passed = results.filter(result => result.passed).length;
    const failed = results.filter(result => !result.passed).length;

    console.log(`PASSED: ${passed}`);
    console.log(`FAILED: ${failed}`);
    console.log("Screenshots: test-results/desktop-homepage.png");
    console.log("             test-results/mobile-homepage.png");

    if (failed > 0) process.exitCode = 1;

  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error("\nTEST RUN ERROR:", error);
  process.exitCode = 1;
});
