# Sechurplets Studio Website

Static website for Sechurplets Studio, built with semantic HTML, CSS and vanilla JavaScript.

## Development

This project has no frontend build step. Serve the project root with a local static server, then open the local URL in a browser.

Install the browser-test dependency:

```powershell
npm install
npx playwright install chromium
```

Run the Playwright checks:

```powershell
npm test
```

## Structure

- `index.html` — website content and page structure
- `css/style.css` — responsive visual system and layout
- `js/script.js` — brand intro handoff, navigation and reveal interactions
- `brand/` — existing fullscreen brand introduction
- `images/generated/` — 29 optimized WebP derivatives of the supplied visual asset collection
- `images/portfolio/` — existing Highland Hotel and Coffee Shop project images
- `tests/` — Playwright regression checks

## Visual asset integrity

The supplied 29 JPEG originals are retained separately by the project owner. Website-ready WebP derivatives are named `01-...` through `29-...` in `images/generated/`. AI-generated portfolio illustrations are explicitly labelled as concepts and must not be represented as verified client work.

## Before production

- Confirm the published contact email address.
- Verify the existing brand intro animation completes correctly.
- Verify Vercel deployment settings and production behavior.
- Run the Playwright suite at desktop and mobile viewports.
