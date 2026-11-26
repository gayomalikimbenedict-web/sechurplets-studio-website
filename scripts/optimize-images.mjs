import fs from "node:fs/promises";
import path from "node:path";
import sharp from "sharp";

const root = path.resolve("public/images");

const files = [
  "home/hero-main-sechurplets-studio.jpg",
  "home/contact-collaboration-cta.jpg",
  "about/company-introduction-digital-studio.jpg",
  "services/service-custom-software-engineering.jpg",
  "services/service-proprietary-digital-products.jpg",
  "services/service-ui-ux-product-strategy.jpg",
  "process/process-development-methodology.jpg",
  "portfolio/portfolio-conceptual-showcase.jpg",
  "social/og-social-share-default.jpg",
  "insights/insights-blog-banner.jpg",
  "system/system-status-404.jpg"
];

const jobs = files.map(relative => ({
  source: path.join(root, relative),
  destination: path.join(
    root,
    relative.replace(/\.jpe?g$/i, ".webp")
  )
}));

// Validate all files before converting anything.
for (const job of jobs) {
  await fs.access(job.source);

  try {
    await fs.access(job.destination);
    throw new Error(`WebP destination already exists: ${job.destination}`);
  } catch (error) {
    if (error.code !== "ENOENT") throw error;
  }
}

let originalTotal = 0;
let webpTotal = 0;

console.log("\nStarting Sechurplets Studio image optimization...\n");

for (const job of jobs) {
  const original = await fs.stat(job.source);
  const metadata = await sharp(job.source).metadata();

  await sharp(job.source)
    .rotate()
    .webp({
      quality: 84,
      effort: 5
    })
    .toFile(job.destination);

  const optimized = await fs.stat(job.destination);
  const optimizedMetadata = await sharp(job.destination).metadata();

  originalTotal += original.size;
  webpTotal += optimized.size;

  console.log(`Completed: ${path.basename(job.destination)}`);
  console.log(`  Original: ${metadata.width}x${metadata.height}`);
  console.log(`  WebP:     ${optimizedMetadata.width}x${optimizedMetadata.height}`);
  console.log(`  JPG:      ${(original.size / 1024).toFixed(1)} KB`);
  console.log(`  WebP:     ${(optimized.size / 1024).toFixed(1)} KB\n`);
}

const savings = originalTotal - webpTotal;
const percentage = (savings / originalTotal) * 100;

console.log("----------------------------------------");
console.log("IMAGE OPTIMIZATION COMPLETED");
console.log(`Images converted: ${jobs.length}`);
console.log(`Original total:   ${(originalTotal / 1024 / 1024).toFixed(2)} MB`);
console.log(`WebP total:       ${(webpTotal / 1024 / 1024).toFixed(2)} MB`);
console.log(`Space saved:      ${(savings / 1024 / 1024).toFixed(2)} MB`);
console.log(`Reduction:        ${percentage.toFixed(1)}%`);
console.log("----------------------------------------");
