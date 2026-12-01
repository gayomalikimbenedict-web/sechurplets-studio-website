document.addEventListener('DOMContentLoaded', () => {
  'use strict';

  // Cinematic brand intro: retain the approved existing animation and its completion event.
  const intro = document.getElementById('sechurplets-logo-intro');
  const introFrame = document.getElementById('sechurplets-logo-intro-frame');
  const introKey = 'sechurplets-logo-intro-played';
  const closeIntro = () => {
    if (!intro || intro.dataset.closing === 'true') return;
    intro.dataset.closing = 'true';
    try { sessionStorage.setItem(introKey, 'yes'); } catch (_) {}
    intro.classList.add('is-leaving');
    window.setTimeout(() => intro.remove(), 750);
  };
  if (intro && introFrame) {
    let played = false;
    try { played = sessionStorage.getItem(introKey) === 'yes'; } catch (_) {}
    if (played || window.matchMedia('(prefers-reduced-motion: reduce)').matches) intro.remove();
    else window.addEventListener('message', event => {
      if (event.source === introFrame.contentWindow && event.data?.type === 'sechurplets-logo-intro-complete') closeIntro();
    });
    // Fail-safe so a blocked or interrupted iframe cannot leave the page inaccessible.
    window.setTimeout(() => { if (intro.isConnected) closeIntro(); }, 12000);
  }

  // Mobile navigation with Escape, outside-click and link-close support.
  const toggle = document.getElementById('mobile-menu-toggle');
  const nav = document.getElementById('primary-navigation');
  const setMenu = open => {
    if (!toggle || !nav) return;
    nav.classList.toggle('is-open', open);
    toggle.setAttribute('aria-expanded', String(open));
    toggle.setAttribute('aria-label', open ? 'Close navigation menu' : 'Open navigation menu');
    document.body.classList.toggle('menu-open', open);
  };
  toggle?.addEventListener('click', () => setMenu(toggle.getAttribute('aria-expanded') !== 'true'));
  nav?.querySelectorAll('a').forEach(link => link.addEventListener('click', () => setMenu(false)));
  document.addEventListener('keydown', event => { if (event.key === 'Escape') setMenu(false); });
  document.addEventListener('click', event => {
    if (nav?.classList.contains('is-open') && !nav.contains(event.target) && !toggle?.contains(event.target)) setMenu(false);
  });
  window.matchMedia('(min-width: 901px)').addEventListener('change', event => { if (event.matches) setMenu(false); });

  // Subtle reveal motion; content remains visible when reduced motion is requested.
  const revealItems = document.querySelectorAll('.capability-card, .solution-row, .concept-card, .process-grid article, .intro-grid > *, .section-head');
  if ('IntersectionObserver' in window && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    revealItems.forEach(item => item.classList.add('reveal'));
    const observer = new IntersectionObserver(entries => entries.forEach(entry => {
      if (entry.isIntersecting) { entry.target.classList.add('is-visible'); observer.unobserve(entry.target); }
    }), { threshold: 0.12 });
    revealItems.forEach(item => observer.observe(item));
  }

  // Contact form submission with Cloudflare Turnstile verification.
  // Global callbacks are required by Turnstile's data-callback attributes.
  window.onContactTurnstileSuccess = token => {
    window.__contactTurnstileToken = token || '';
  };

  window.onContactTurnstileExpired = () => {
    window.__contactTurnstileToken = '';
  };

  // Contact form API integration.
  const contactForm = document.getElementById('contact-form');

  if (contactForm) {
    const submitButton = document.getElementById('contact-submit');
    const status = document.getElementById('contact-form-status');

    const showContactStatus = (message, type = '') => {
      if (!status) return;
      status.textContent = message;
      status.classList.remove('is-error', 'is-success');
      if (type) status.classList.add(type);
    };

    const resetTurnstile = () => {
      window.__contactTurnstileToken = '';

      if (window.turnstile && typeof window.turnstile.reset === 'function') {
        window.turnstile.reset();
      }
    };

    contactForm.addEventListener('submit', async event => {
      event.preventDefault();

      if (!contactForm.checkValidity()) {
        contactForm.reportValidity();
        return;
      }

      const apiBase = (contactForm.dataset.apiBase || '').trim().replace(/\/$/, '');

      if (!apiBase) {
        showContactStatus(
          'The inquiry form is not available yet. Please try again later.',
          'is-error'
        );
        return;
      }

      if (!apiBase.startsWith('https://')) {
        showContactStatus(
          'The inquiry service is not securely configured.',
          'is-error'
        );
        return;
      }

      const turnstileToken = window.__contactTurnstileToken || '';

      if (!turnstileToken) {
        showContactStatus(
          'Please complete the security verification.',
          'is-error'
        );
        return;
      }

      const payload = {
        full_name: contactForm.elements.full_name.value.trim(),
        email: contactForm.elements.email.value.trim(),
        message: contactForm.elements.message.value.trim(),
        turnstile_token: turnstileToken
      };

      if (submitButton) submitButton.disabled = true;
      showContactStatus('Sending your inquiry...');

      try {
        const response = await fetch(`${apiBase}/api/contact`, {
          method: 'POST',
          mode: 'cors',
          credentials: 'omit',
          cache: 'no-store',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(payload)
        });

        let result = null;

        try {
          result = await response.json();
        } catch (_) {
          result = null;
        }

        if (response.status === 429) {
          showContactStatus(
            'Too many attempts. Please wait a moment before trying again.',
            'is-error'
          );
          resetTurnstile();
          return;
        }

        if (response.status === 400) {
          showContactStatus(
            'Please check your details and complete the security verification again.',
            'is-error'
          );
          resetTurnstile();
          return;
        }

        if (!response.ok || result?.status !== 'received') {
          showContactStatus(
            'We could not submit your inquiry. Please try again later.',
            'is-error'
          );
          resetTurnstile();
          return;
        }

        contactForm.reset();
        resetTurnstile();

        showContactStatus(
          'Your inquiry has been received. Thank you for contacting Sechurplets Studio.',
          'is-success'
        );
      } catch (_) {
        showContactStatus(
          'We could not confirm your submission. Please try again later.',
          'is-error'
        );
        resetTurnstile();
      } finally {
        if (submitButton) submitButton.disabled = false;
      }
    });
  }
  const year = document.getElementById('copyright-year');
  if (year) year.textContent = new Date().getFullYear();
});
