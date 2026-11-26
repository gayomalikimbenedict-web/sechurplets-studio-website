
$ErrorActionPreference = "Stop"

$file = ".\src\pages\index.astro"
$fullPath = (Resolve-Path $file).Path
$content = [System.IO.File]::ReadAllText($fullPath)

# Normalize line endings so Windows CRLF files and script LF strings match.
$content = $content.Replace("`r`n", "`n").Replace("`r", "`n")

function Replace-Once {
    param(
        [string]$Source,
        [string]$Old,
        [string]$New,
        [string]$Name
    )

    $first = $Source.IndexOf($Old, [StringComparison]::Ordinal)
    $last = $Source.LastIndexOf($Old, [StringComparison]::Ordinal)

    if ($first -lt 0 -or $first -ne $last) {
        throw "Validation failed: $Name. No homepage changes were written."
    }

    return $Source.Substring(0, $first) + $New +
        $Source.Substring($first + $Old.Length)
}

# Confirm every required image exists before preparing changes.
$images = @(
    "public/images/about/company-introduction-digital-studio.webp",
    "public/images/services/service-custom-software-engineering.webp",
    "public/images/services/service-proprietary-digital-products.webp",
    "public/images/services/service-ui-ux-product-strategy.webp",
    "public/images/process/process-development-methodology.webp",
    "public/images/portfolio/portfolio-conceptual-showcase.webp",
    "public/images/home/contact-collaboration-cta.webp"
)

foreach ($image in $images) {
    if (-not (Test-Path $image -PathType Leaf)) {
        throw "Missing image: $image. Homepage was not changed."
    }
}

Write-Host "All seven image assets verified." -ForegroundColor Green

# 1. Add a separate image map without changing the existing service objects.
$content = Replace-Once $content `
'const principles = [' `
@'
const serviceImages = {
  "01": "/images/services/service-custom-software-engineering.webp",
  "02": "/images/services/service-proprietary-digital-products.webp",
  "03": "/images/services/service-ui-ux-product-strategy.webp"
};

const principles = [
'@ `
'Service image mapping'

# 2. Add the About image inside the existing introduction copy.
$content = Replace-Once $content `
'        <div class="intro-copy">' `
@'
        <div class="intro-copy">
          <img
            class="section-image about-image"
            src="/images/about/company-introduction-digital-studio.webp"
            alt="Sechurplets Studio digital product development"
            loading="lazy"
            decoding="async"
          />
'@ `
'About image insertion'

# 3. Add relevant images to the first three service cards.
$content = Replace-Once $content `
'              <div class="service-accent"></div>' `
@'
              <div class="service-accent"></div>
              {serviceImages[service.number] && (
                <img
                  class="service-image"
                  src={serviceImages[service.number]}
                  alt={`${service.title} service`}
                  loading="lazy"
                  decoding="async"
                />
              )}
'@ `
'Service card image insertion'

# 4. Add the product image inside the existing products-copy column.
$content = Replace-Once $content `
'        <div class="product-feature-list">' `
@'
        <div class="product-feature-list">
          <img
            class="section-image products-image"
            src="/images/services/service-proprietary-digital-products.webp"
            alt="Proprietary digital product experiences"
            loading="lazy"
            decoding="async"
          />
'@ `
'Products image insertion'

# 5. Add a separate conceptual showcase after the real project showcase.
$content = Replace-Once $content `
'    <FeaturedProjects />' `
@'
    <FeaturedProjects />

    <!-- CONCEPTUAL PRODUCT SHOWCASE -->
    <section class="concept-section section-padding">
      <div class="container-site concept-grid">
        <div class="concept-copy">
          <span class="section-eyebrow">DESIGNING WHAT IS POSSIBLE</span>
          <h2>
            Ideas shaped into
            <span class="text-gradient-brand">digital experiences.</span>
          </h2>
          <p>
            This visual represents a conceptual product direction.
            It is not presented as a published client project.
          </p>
        </div>

        <img
          class="section-image concept-image"
          src="/images/portfolio/portfolio-conceptual-showcase.webp"
          alt="Conceptual digital product showcase"
          loading="lazy"
          decoding="async"
        />
      </div>
    </section>
'@ `
'Concept showcase insertion'

# 6. Add the methodology image before the principles cards.
$content = Replace-Once $content `
'        <div class="principles-grid">' `
@'
        <img
          class="section-image process-image"
          src="/images/process/process-development-methodology.webp"
          alt="Sechurplets Studio development methodology"
          loading="lazy"
          decoding="async"
        />

        <div class="principles-grid">
'@ `
'Development methodology image insertion'

# 7. Add the collaboration image inside the contact section.
$content = Replace-Once $content `
'        <span class="section-eyebrow">LET''S MOVE FORWARD</span>' `
@'
        <img
          class="section-image contact-image"
          src="/images/home/contact-collaboration-cta.webp"
          alt="Collaborative digital product development"
          loading="lazy"
          decoding="async"
        />
        <span class="section-eyebrow">LET''S MOVE FORWARD</span>
'@ `
'Contact image insertion'

# 8. Add styling before the existing responsive CSS.
$content = Replace-Once $content `
'  /* RESPONSIVE */' `
@'
  /* IMAGE INTEGRATION */
  .section-image {
    display: block;
    width: 100%;
    height: auto;
    border-radius: 20px;
    object-fit: cover;
  }

  .about-image {
    margin: 26px 0;
    aspect-ratio: 16 / 10;
    box-shadow: 0 18px 45px rgba(10, 22, 40, 0.10);
  }

  .service-image {
    display: block;
    width: 100%;
    aspect-ratio: 16 / 10;
    margin-top: 22px;
    border-radius: 12px;
    object-fit: cover;
  }

  .products-image {
    margin-bottom: 24px;
    aspect-ratio: 16 / 10;
  }

  .concept-section {
    overflow: hidden;
    background: #0E1B2E;
    color: #FFFFFF;
  }

  .concept-grid {
    display: grid;
    grid-template-columns: 0.85fr 1.15fr;
    align-items: center;
    gap: 64px;
  }

  .concept-copy h2 {
    margin: 18px 0;
    font-size: clamp(34px, 4vw, 52px);
    font-weight: 800;
    letter-spacing: -2px;
    line-height: 1.15;
  }

  .concept-copy p {
    color: rgba(255, 255, 255, 0.72);
    font-size: 15px;
    line-height: 1.9;
  }

  .concept-image {
    aspect-ratio: 16 / 10;
    box-shadow: 0 25px 65px rgba(0, 0, 0, 0.3);
  }

  .process-image {
    margin-bottom: 38px;
    aspect-ratio: 21 / 9;
  }

  .contact-image {
    max-width: 760px;
    margin: 0 auto 42px;
    aspect-ratio: 16 / 7;
    box-shadow: 0 18px 45px rgba(10, 22, 40, 0.09);
  }

  @media (max-width: 700px) {
    .concept-grid {
      grid-template-columns: 1fr;
      gap: 30px;
    }

    .concept-copy h2 {
      font-size: 37px;
      letter-spacing: -1.5px;
    }

    .process-image,
    .contact-image {
      aspect-ratio: 16 / 10;
    }

    .about-image {
      margin: 22px 0;
    }
  }

  /* RESPONSIVE */
'@ `
'Image styling insertion'

# Save only after all asset and insertion-point validations succeed.
$utf8 = New-Object System.Text.UTF8Encoding($false)
[System.IO.File]::WriteAllText($fullPath, $content, $utf8)

Write-Host ""
Write-Host "SUCCESS: HOMEPAGE IMAGE INTEGRATION FINISHED." -ForegroundColor Green
Write-Host "Seven image assets verified."
Write-Host "Existing service descriptions and four service cards preserved."
Write-Host "Existing project showcase and logo animation files untouched."
