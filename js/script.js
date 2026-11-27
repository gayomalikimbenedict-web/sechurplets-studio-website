document.addEventListener("DOMContentLoaded", () => {
    "use strict";

    /* =========================================
       BRAND INTRO
    ========================================= */

    const intro = document.getElementById("sechurplets-logo-intro");
    const introFrame = document.getElementById("sechurplets-logo-intro-frame");
    const skipIntro = document.getElementById("intro-skip");
    const introSessionKey = "sechurplets-logo-intro-played";

    function closeIntro() {
        if (!intro || intro.dataset.closing === "true") return;

        intro.dataset.closing = "true";

        try {
            sessionStorage.setItem(introSessionKey, "yes");
        } catch (error) {
            console.warn("Unable to save intro session state:", error);
        }

        intro.classList.add("is-leaving");

        window.setTimeout(() => {
            intro.remove();
        }, 700);
    }

    if (intro && introFrame) {
        let introAlreadyPlayed = false;

        try {
            introAlreadyPlayed = sessionStorage.getItem(introSessionKey) === "yes";
        } catch (error) {
            console.warn("Unable to read intro session state:", error);
        }

        if (introAlreadyPlayed || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
            intro.remove();
        } else {
            window.addEventListener("message", (event) => {
                if (event.source !== introFrame.contentWindow) return;
                if (event.data?.type !== "sechurplets-logo-intro-complete") return;

                closeIntro();
            });

            skipIntro?.addEventListener("click", closeIntro);
        }
    }

    /* =========================================
       MOBILE NAVIGATION
    ========================================= */

    const menuToggle = document.getElementById("mobile-menu-toggle");
    const navigation = document.getElementById("primary-navigation");
    const mobileBreakpoint = window.matchMedia("(max-width: 760px)");

    function closeMenu() {
        if (!menuToggle || !navigation) return;

        navigation.classList.remove("is-open");
        menuToggle.setAttribute("aria-expanded", "false");
        menuToggle.setAttribute("aria-label", "Open navigation menu");
        document.body.classList.remove("menu-open");
    }

    function openMenu() {
        if (!menuToggle || !navigation) return;

        navigation.classList.add("is-open");
        menuToggle.setAttribute("aria-expanded", "true");
        menuToggle.setAttribute("aria-label", "Close navigation menu");
        document.body.classList.add("menu-open");
    }

    menuToggle?.addEventListener("click", () => {
        const isOpen = menuToggle.getAttribute("aria-expanded") === "true";

        if (isOpen) {
            closeMenu();
        } else {
            openMenu();
        }
    });

    navigation?.querySelectorAll("a").forEach((link) => {
        link.addEventListener("click", closeMenu);
    });

    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") {
            closeMenu();
        }
    });

    document.addEventListener("click", (event) => {
        if (!navigation || !menuToggle) return;

        if (
            mobileBreakpoint.matches &&
            navigation.classList.contains("is-open") &&
            !navigation.contains(event.target) &&
            !menuToggle.contains(event.target)
        ) {
            closeMenu();
        }
    });

    mobileBreakpoint.addEventListener("change", (event) => {
        if (!event.matches) closeMenu();
    });

    /* =========================================
       HERO SLIDER
    ========================================= */

    const heroSlides = [
        {
            eyebrow: "DIGITAL PRODUCTS & SOFTWARE SOLUTIONS",
            title: 'Digital Products,<br><span class="text-gradient-brand">Built With Intention.</span>',
            description: "We turn meaningful ideas into thoughtful digital experiences, practical software, and useful products.",
            cta: "Explore what we build",
            href: "#services"
        },
        {
            eyebrow: "PEOPLE FIRST. PURPOSE ALWAYS.",
            title: 'Ideas Shaped<br><span class="text-gradient-brand">Around People.</span>',
            description: "Every meaningful digital experience begins with understanding the people it is designed to serve.",
            cta: "Get to know us",
            href: "#about"
        },
        {
            eyebrow: "CUSTOM SOFTWARE DEVELOPMENT",
            title: 'Software That<br><span class="text-gradient-brand">Solves Real Needs.</span>',
            description: "We create purpose-built software and digital solutions shaped around practical requirements.",
            cta: "Explore our services",
            href: "#services"
        },
        {
            eyebrow: "DIGITAL PRODUCT DEVELOPMENT",
            title: 'Digital Products<br><span class="text-gradient-brand">Made to Work.</span>',
            description: "Useful tools and thoughtful digital products designed to make everyday work better.",
            cta: "Explore our products",
            href: "#products"
        },
        {
            eyebrow: "OUR DEVELOPMENT APPROACH",
            title: 'Thoughtful Building.<br><span class="text-gradient-brand">Continuous Progress.</span>',
            description: "We build with intention, learn through execution, and continuously improve what we create.",
            cta: "Discover our approach",
            href: "#approach"
        }
    ];

    const heroEyebrow = document.getElementById("hero-eyebrow");
    const heroTitle = document.getElementById("hero-title");
    const heroDescription = document.getElementById("hero-description");
    const heroCTA = document.getElementById("hero-cta");
    const heroCurrent = document.getElementById("hero-current");
    const heroPrev = document.getElementById("hero-prev");
    const heroNext = document.getElementById("hero-next");
    const heroPreviews = document.querySelectorAll(".hero-preview");

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    let currentSlide = 0;
    let heroTimer = null;

    function showHeroSlide(index) {
        currentSlide = (index + heroSlides.length) % heroSlides.length;

        const slide = heroSlides[currentSlide];

        heroEyebrow.textContent = slide.eyebrow;
        heroTitle.innerHTML = slide.title;
        heroDescription.textContent = slide.description;
        heroCTA.innerHTML = `${slide.cta} <span aria-hidden="true">↗</span>`;
        heroCTA.href = slide.href;
        heroCurrent.textContent = String(currentSlide + 1).padStart(2, "0");

        heroPreviews.forEach((preview) => {
            const isActive = Number(preview.dataset.slide) === currentSlide;

            preview.classList.toggle("active", isActive);

            if (isActive) {
                preview.setAttribute("aria-current", "true");
            } else {
                preview.removeAttribute("aria-current");
            }
        });
    }

    function stopHeroAutoplay() {
        if (heroTimer) {
            window.clearInterval(heroTimer);
            heroTimer = null;
        }
    }

    function startHeroAutoplay() {
        stopHeroAutoplay();

        if (reducedMotion.matches || document.hidden) return;

        heroTimer = window.setInterval(() => {
            showHeroSlide(currentSlide + 1);
        }, 7000);
    }

    function moveHeroSlide(direction) {
        showHeroSlide(currentSlide + direction);
        startHeroAutoplay();
    }

    heroPrev?.addEventListener("click", () => moveHeroSlide(-1));
    heroNext?.addEventListener("click", () => moveHeroSlide(1));

    heroPreviews.forEach((preview) => {
        preview.addEventListener("click", () => {
            showHeroSlide(Number(preview.dataset.slide));
            startHeroAutoplay();
        });
    });

    document.addEventListener("visibilitychange", () => {
        if (document.hidden) {
            stopHeroAutoplay();
        } else {
            startHeroAutoplay();
        }
    });

    reducedMotion.addEventListener("change", () => {
        if (reducedMotion.matches) {
            stopHeroAutoplay();
        } else {
            startHeroAutoplay();
        }
    });

    showHeroSlide(0);
    startHeroAutoplay();

    /* =========================================
       PORTFOLIO NAVIGATION
    ========================================= */

    const portfolioTrack = document.getElementById("portfolio-track");
    const portfolioPrev = document.getElementById("portfolio-prev");
    const portfolioNext = document.getElementById("portfolio-next");
    const portfolioProgress = document.getElementById("portfolio-progress");

    if (portfolioTrack && portfolioPrev && portfolioNext && portfolioProgress) {
        const projectCards = Array.from(
            portfolioTrack.querySelectorAll(".project-card")
        );

        let portfolioIndex = 0;

        function updatePortfolio() {
            const total = projectCards.length;

            portfolioPrev.disabled = portfolioIndex <= 0;
            portfolioNext.disabled = portfolioIndex >= total - 1;

            const progress = total > 0
                ? ((portfolioIndex + 1) / total) * 100
                : 0;

            portfolioProgress.style.width = `${progress}%`;
        }

        function movePortfolio(direction) {
            const total = projectCards.length;

            portfolioIndex = Math.max(
                0,
                Math.min(total - 1, portfolioIndex + direction)
            );

            if (projectCards[portfolioIndex]) {
                projectCards[portfolioIndex].scrollIntoView({
                    behavior: reducedMotion.matches ? "auto" : "smooth",
                    block: "nearest",
                    inline: "nearest"
                });
            }

            updatePortfolio();
        }

        portfolioPrev.addEventListener("click", () => movePortfolio(-1));
        portfolioNext.addEventListener("click", () => movePortfolio(1));

        if (projectCards.length <= 1) {
            portfolioPrev.disabled = true;
            portfolioNext.disabled = true;
        } else {
            portfolioPrev.disabled = true;
        }

        updatePortfolio();
    }

    /* =========================================
       COPYRIGHT
    ========================================= */

    const copyrightYear = document.getElementById("copyright-year");

    if (copyrightYear) {
        copyrightYear.textContent = new Date().getFullYear();
    }

});
