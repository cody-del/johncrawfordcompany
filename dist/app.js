// GA4 phone_click for every tap-to-call link (header Call now, hero, footer, contact page and any
// added later): one capture-phase listener, so a handler that stops the click can't hide it. It sits
// first so an error further down can't keep it from installing. Same rule as generate_lead: gtag
// exists only on www.johncrawfordcompany.com after the visitor allows Performance cookies, so before
// consent (and on previews) nothing is sent or queued. GA4 only, no Ads or Meta event.
document.addEventListener('click', event => {
  const link = event.target.closest?.('a[href^="tel:"]');
  if (!link) return;
  try {
    if (typeof gtag === 'function') gtag('event', 'phone_click', {
      link_url: link.getAttribute('href'),
      link_text: link.textContent.replace(/\s+/g, ' ').trim().slice(0, 100),
    });
  } catch {}
}, true);

const menuToggle = document.querySelector('.menu-toggle');
const navigation = document.querySelector('.main-navigation');
const dropdowns = [...document.querySelectorAll('.nav-dropdown, .header-call')];
const headerCall = document.querySelector('.header-call');

if (menuToggle && navigation) {
function closeMenus(restoreFocus = false) {
  navigation.classList.remove('is-open');
  menuToggle.setAttribute('aria-expanded', 'false');
  dropdowns.forEach(dropdown => { dropdown.open = false; });
  if (restoreFocus) menuToggle.focus();
}

menuToggle.addEventListener('click', () => {
  const open = menuToggle.getAttribute('aria-expanded') !== 'true';
  navigation.classList.toggle('is-open', open);
  menuToggle.setAttribute('aria-expanded', String(open));
  dropdowns.forEach(dropdown => { dropdown.open = false; });
});

dropdowns.forEach(dropdown => {
  dropdown.addEventListener('toggle', () => {
    if (!dropdown.open) return;
    if (dropdown === headerCall) {
      navigation.classList.remove('is-open');
      menuToggle.setAttribute('aria-expanded', 'false');
    }
    dropdowns.forEach(other => {
      if (other !== dropdown) other.open = false;
    });
  });
});

navigation.addEventListener('click', event => {
  if (event.target.closest('a')) closeMenus();
});

document.addEventListener('click', event => {
  if (!event.target.closest('.site-header')) closeMenus();
  else if (headerCall?.open && !event.target.closest('.header-call')) headerCall.open = false;
});

document.addEventListener('keydown', event => {
  if (event.key !== 'Escape') return;
  if (navigation.classList.contains('is-open')) closeMenus(true);
  else dropdowns.forEach(dropdown => {
    if (dropdown.open) {
      dropdown.open = false;
      dropdown.querySelector('summary').focus();
    }
  });
});

window.matchMedia('(min-width: 1024px)').addEventListener('change', () => closeMenus());
}
document.querySelector('#year').textContent = new Date().getFullYear();

document.querySelectorAll('[data-landing-dialog]').forEach(button => {
  button.addEventListener('click', () => {
    document.getElementById(button.dataset.landingDialog)?.showModal();
  });
});

const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
const hero = document.querySelector('.hero');
const heroVideo = document.querySelector('#hero-video');
const videoToggle = document.querySelector('.hero-video-toggle');
if (hero && heroVideo && videoToggle) {
const mobileVideo = window.matchMedia('(max-width: 700px)');
const connection = navigator.connection;
let wantsPlayback = !reduceMotion.matches && !connection?.saveData;
let heroVisible = true;
let userPaused = false;

function updateVideoLabel() {
  const label = wantsPlayback ? 'Pause background video' : 'Play background video';
  videoToggle.setAttribute('aria-label', label);
  videoToggle.title = label;
  videoToggle.dataset.playing = String(wantsPlayback);
}

function ensureVideoSource() {
  const source = mobileVideo.matches ? heroVideo.dataset.mobileSrc : heroVideo.dataset.desktopSrc;
  if (heroVideo.getAttribute('src') === source) return;
  heroVideo.closest('.hero-media').classList.remove('is-ready');
  heroVideo.src = source;
  heroVideo.load();
}

function syncVideoPlayback() {
  updateVideoLabel();
  if (!wantsPlayback || !heroVisible || document.hidden) {
    heroVideo.pause();
    return;
  }
  ensureVideoSource();
  heroVideo.play().catch(error => {
    if (error.name !== 'AbortError' && heroVisible && !document.hidden) {
      wantsPlayback = false;
      updateVideoLabel();
    }
  });
}

if (heroVideo.canPlayType('video/mp4')) {
  heroVideo.muted = true;
  heroVideo.defaultMuted = true;
  videoToggle.hidden = false;
  videoToggle.addEventListener('click', () => {
    wantsPlayback = !wantsPlayback;
    userPaused = !wantsPlayback;
    syncVideoPlayback();
  });
  heroVideo.addEventListener('playing', () => {
    heroVideo.closest('.hero-media').classList.add('is-ready');
  });
  heroVideo.addEventListener('error', () => {
    wantsPlayback = false;
    heroVideo.closest('.hero-media').classList.remove('is-ready');
    videoToggle.hidden = true;
  });
  reduceMotion.addEventListener('change', () => {
    wantsPlayback = !userPaused && !reduceMotion.matches && !connection?.saveData;
    syncVideoPlayback();
  });
  mobileVideo.addEventListener('change', syncVideoPlayback);
  document.addEventListener('visibilitychange', syncVideoPlayback);
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(([entry]) => {
      heroVisible = entry.isIntersecting;
      syncVideoPlayback();
    }, { threshold: 0 }).observe(hero);
  }
  syncVideoPlayback();
}
}

const reviewsSection = document.querySelector('.reviews');
const reviewsTrack = document.querySelector('.reviews-track');
const reviewCards = [...document.querySelectorAll('.review-card')];
const reviewPosition = document.querySelector('.reviews-position');
const reviewDialog = document.querySelector('#review-dialog');

if (reviewsSection && reviewsTrack && reviewCards.length) {
  reviewsSection.classList.add('is-ready');
  const previousReviews = document.querySelector('.reviews-previous');
  const nextReviews = document.querySelector('.reviews-next');
  const reviewStep = () => reviewCards[1].offsetLeft - reviewCards[0].offsetLeft;
  let reviewTarget = reviewsTrack.scrollLeft;

  function updateReviews() {
    reviewTarget = reviewsTrack.scrollLeft;
    const visibleCount = Math.min(reviewCards.length, Math.round(reviewsTrack.clientWidth / reviewStep()));
    const first = Math.min(reviewCards.length - visibleCount, Math.max(0, Math.round(reviewsTrack.scrollLeft / reviewStep())));
    reviewPosition.textContent = `${first + 1}–${Math.min(first + visibleCount, reviewCards.length)} of ${reviewCards.length}`;
    previousReviews.hidden = nextReviews.hidden = reviewCards.length <= visibleCount;
    reviewCards.forEach(card => {
      const quote = card.querySelector('.review-quote');
      card.querySelector('.review-read-more').hidden = quote.scrollHeight <= quote.clientHeight + 1;
    });
  }

  function moveReviews(direction) {
    const maxScroll = reviewsTrack.scrollWidth - reviewsTrack.clientWidth;
    let destination = reviewTarget + direction * reviewStep();
    if (direction > 0 && reviewTarget >= maxScroll - 2) destination = 0;
    if (direction < 0 && reviewTarget <= 2) destination = maxScroll;
    reviewTarget = Math.max(0, Math.min(maxScroll, destination));
    reviewsTrack.scrollTo({ left: reviewTarget, behavior: reduceMotion.matches ? 'instant' : 'smooth' });
  }

  previousReviews.addEventListener('click', () => moveReviews(-1));
  nextReviews.addEventListener('click', () => moveReviews(1));
  reviewsTrack.addEventListener('keydown', event => {
    if (event.target !== reviewsTrack || !['ArrowLeft', 'ArrowRight'].includes(event.key)) return;
    event.preventDefault();
    moveReviews(event.key === 'ArrowRight' ? 1 : -1);
  });
  let reviewScrollTimer;
  reviewsTrack.addEventListener('scroll', () => {
    clearTimeout(reviewScrollTimer);
    reviewScrollTimer = setTimeout(updateReviews, 150);
  }, { passive: true });
  new ResizeObserver(updateReviews).observe(reviewsTrack);
  document.fonts.ready.then(updateReviews);

  reviewCards.forEach(card => {
    card.querySelector('.review-read-more').addEventListener('click', () => {
      document.querySelector('#review-dialog-name').textContent = card.querySelector('.review-name').textContent;
      document.querySelector('.review-dialog-quote').textContent = card.querySelector('.review-quote').textContent;
      reviewDialog.showModal();
    });
  });
  updateReviews();
}

// Cloudflare Turnstile: an invisible human check on every lead form; netlify/lib/turnstile.mjs
// checks its token. One widget serves both John Crawford sites. Other hosts, such as Netlify
// previews, get Cloudflare's always-pass test key. The widget is "John Crawford lead forms" in the
// gbp@shadestrategy.com Cloudflare account; the server only checks once TURNSTILE_SECRET_KEY is set.
const TURNSTILE_LIVE_HOSTS = ['www.johncrawfordcompany.com', 'johncrawfordcompany.com', 'go.johncrawfordcompany.com'];
const TURNSTILE_SITE_KEY = TURNSTILE_LIVE_HOSTS.includes(location.hostname) ? '0x4AAAAAAF1MJ5a53NsFXu0h' : '1x00000000000000000000AA';
// Cloudflare honours a token for 300 s. One older than this is swapped for a fresh one before
// sending, so a visitor who took a while (or left the tab in the background) isn't refused.
const TURNSTILE_MAX_TOKEN_AGE_MS = 270000;
let turnstileLoaded;
function humanCheck(form) {
  if (!TURNSTILE_SITE_KEY) return { token: async () => '', reset() {} };
  turnstileLoaded ??= new Promise((resolve, reject) => {
    window.onTurnstileLoad = resolve;
    document.head.append(Object.assign(document.createElement('script'), {
      src: 'https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit&onload=onTurnstileLoad', async: true, onerror: reject,
    }));
  });
  const container = Object.assign(document.createElement('div'), { className: 'lead-form-turnstile' });
  form.querySelector('button[type="submit"]').before(container);
  let widget;
  let failed = false;
  let needsTick = false;
  // When the current token arrived (0 = none yet, or it was just reset).
  let issuedAt = 0;
  turnstileLoaded.then(() => {
    widget = turnstile.render(container, {
      sitekey: TURNSTILE_SITE_KEY, action: form.dataset.leadForm, size: 'flexible', appearance: 'interaction-only',
      'refresh-expired': 'auto',
      callback: () => { issuedAt = Date.now(); },
      'before-interactive-callback': () => { needsTick = true; },
      'error-callback': () => { failed = true; },
    });
  }, () => { failed = true; });
  return {
    // The token; '' when the check couldn't run (the server then decides); null while the
    // visitor still has to tick the box.
    async token() {
      // A token Cloudflare marks expired, or one close to it, is swapped for a fresh one first.
      try {
        if (widget !== undefined && !failed
          && (turnstile.isExpired?.(widget) || (issuedAt && Date.now() - issuedAt > TURNSTILE_MAX_TOKEN_AGE_MS))) {
          issuedAt = 0;
          turnstile.reset(widget);
        }
      } catch {}
      for (let waited = 0; waited < 8000; waited += 200) {
        if (failed) return '';
        const token = widget !== undefined && turnstile.getResponse(widget);
        if (token) return token;
        await new Promise(resolve => setTimeout(resolve, 200));
      }
      return needsTick ? null : '';
    },
    // Tokens work once, so a failed send needs a fresh one.
    reset() { if (widget !== undefined) { issuedAt = 0; turnstile.reset(widget); } },
  };
}

// Lead forms post to /api/lead (netlify/functions/lead.mjs), which sends the lead to GoHighLevel.
// netlify/lib/lead.mjs refuses anything sent sooner than this after the page loads.
const LEAD_MIN_FILL_MS = 3000;
const LEAD_CALL_US = 'We couldn’t confirm your request. Please call (818) 884-5464 before sending it again.';
document.querySelectorAll('form[data-lead-form]').forEach(form => {
  const status = form.querySelector('.lead-form-status');
  const button = form.querySelector('button[type="submit"]');
  const buttonLabel = button.textContent;
  const fields = [...form.querySelectorAll('input:not([type="radio"]):not([type="checkbox"]):not([name="website"]), select, textarea')];
  let pending = false;
  const human = humanCheck(form);

  function problem(field) {
    if (field.type === 'file') {
      if (field.files.length > 5) return 'Please choose up to five photos.';
      if ([...field.files].some(file => !['image/jpeg', 'image/png', 'image/webp'].includes(file.type))) return 'Please choose JPG, PNG or WebP photos.';
      if ([...field.files].some(file => file.size > 20 * 1024 * 1024)) return 'Please choose photos smaller than 20 MB each.';
      return '';
    }
    if (field.type === 'date' && !field.validity.valid) return 'Please enter a valid purchase date or leave it blank.';
    const value = field.value.trim();
    if (!value) return field.required ? 'Please complete the ' + field.labels[0].textContent.toLowerCase() + ' field.' : '';
    if (field.type === 'email' && !field.validity.valid) return 'Please enter a valid email address.';
    if (field.type === 'tel') {
      const digits = value.replace(/\D/g, '');
      if (!(digits.length === 10 || (digits.length === 11 && digits.startsWith('1')))) return 'Please enter a 10-digit US phone number.';
    }
    if (field.name === 'postal-code' && !/^\d{5}$/.test(value)) return 'Please enter a 5-digit ZIP code.';
    return '';
  }

  function show(message, isError) {
    status.textContent = message;
    status.classList.toggle('is-error', isError);
    status.focus();
  }

  fields.forEach(field => field.addEventListener('input', () => {
    if (field.getAttribute('aria-invalid') === 'true' && !problem(field)) field.setAttribute('aria-invalid', 'false');
  }));

  form.addEventListener('submit', async event => {
    event.preventDefault();
    if (pending) return;
    const invalid = fields.filter(field => {
      const error = problem(field);
      field.setAttribute('aria-invalid', String(!!error));
      return error;
    });
    if (invalid.length) {
      show(problem(invalid[0]), true);
      invalid[0].focus();
      return;
    }
    pending = true;
    button.disabled = true;
    button.textContent = 'Sending…';
    form.setAttribute('aria-busy', 'true');
    status.textContent = '';
    try {
      // Someone whose browser autofills the form can be faster than the minimum;
      // wait it out rather than have the lead rejected.
      const wait = LEAD_MIN_FILL_MS + 100 - performance.now();
      const [token] = await Promise.all([human.token(), wait > 0 && new Promise(resolve => setTimeout(resolve, wait))]);
      if (token === null) throw new Error('Please tick the box to confirm you’re a person, then send again.');
      const formData = new FormData(form);
      const photos = [...(form.querySelector('input[type="file"]')?.files ?? [])];
      formData.delete('photos');
      // The optional SMS boxes go as true/false (false when unticked or missing); lead.mjs tags and notes them.
      for (const name of ['sms_transactional', 'sms_marketing']) formData.delete(name);
      const payload = Object.fromEntries(formData);
      payload.smsTransactionalOptIn = form.querySelector('input[name="sms_transactional"]')?.checked === true;
      payload.smsMarketingOptIn = form.querySelector('input[name="sms_marketing"]')?.checked === true;
      payload.form = form.dataset.leadForm;
      payload.page = location.pathname;
      // Time since the page started loading, on this browser's own clock.
      payload.elapsedMs = Math.round(performance.now());
      payload['cf-turnstile-response'] = token;
      let body = JSON.stringify(payload);
      if (photos.length) {
        button.textContent = 'Preparing photos…';
        body = new FormData();
        Object.entries(payload).forEach(([key, value]) => body.append(key, String(value)));
        for (let i = 0; i < photos.length; i++) body.append('photos', await prepareRepairPhoto(photos[i]), `repair-photo-${i + 1}.jpg`);
        button.textContent = 'Sending…';
      }
      const response = await fetch('/api/lead', {
        method: 'POST',
        ...(photos.length ? {} : {headers: { 'Content-Type': 'application/json' }}),
        body,
        // AbortSignal.timeout is missing before Safari 16; send without a timeout there rather than fail.
        signal: AbortSignal.timeout?.(35000),
      });
      const result = await response.json();
      if (!response.ok || result.success !== true) throw new Error(result.error || LEAD_CALL_US);
      form.reset();
      form.classList.add('is-sent');
      show(result.warning || 'Thank you. We received your request and will contact you soon.', false);
      // Meta Pixel lead, only for a lead GHL confirmed and only if the visitor allowed Targeting cookies
      // (otherwise CookieScript never loaded the pixel and fbq doesn't exist). No contact details are sent.
      try { if (typeof fbq === 'function') fbq('track', 'Lead'); } catch {}
      // GA4 lead, same rule: only for a lead GHL confirmed, only if the visitor allowed Performance cookies
      // (gtag exists only on www.johncrawfordcompany.com after consent). No contact details are sent.
      try { if (typeof gtag === 'function') gtag('event', 'generate_lead'); } catch {}
      sendAdsLead(payload.email, result.contactId);
    } catch (error) {
      show(error.name === 'TimeoutError' || error instanceof TypeError || error instanceof SyntaxError ? LEAD_CALL_US : error.message, true);
    } finally {
      if (!form.classList.contains('is-sent')) human.reset();
      pending = false;
      button.disabled = false;
      button.textContent = buttonLabel;
      form.removeAttribute('aria-busy');
    }
  });
  // The button is off in the HTML until this script can handle the form. Sent any earlier, the browser
  // would load the page again with the visitor's name, phone and email in its address, which Google
  // Analytics and Google Ads record.
  button.disabled = false;
});

// Keep the native, keyboard-accessible file picker and show the chosen filenames.
document.querySelectorAll('.repair-upload-field input[type="file"]').forEach(input => {
  const selection = input.form.querySelector('#repair-photo-selection');
  const update = () => {
    selection.textContent = input.files.length ? [...input.files].map(file => file.name).join(', ') : 'No photos selected';
  };
  input.addEventListener('change', update);
  input.form.addEventListener('reset', () => { selection.textContent = 'No photos selected'; });
});

// Google Ads lead: the go. landing pages' "SS - Submit Lead Form" conversion, so an ad visitor who
// sends a form here is counted too. Only for a lead GHL confirmed, and only if the visitor allows
// Targeting cookies at that moment; gtag exists only on the live site after Performance consent.
// The id is the landing pages' own, so someone who sends both forms counts once. Email only (the
// tag hashes it): the SMS policy says phone numbers aren't shared. It rides on this one event, so
// GA4 never receives it. The ad click itself is stored by the GA4 tag on the first page.
function sendAdsLead(email, contactId) {
  try {
    if (typeof gtag !== 'function' || !contactId) return;
    if (!CookieScript.instance.currentState().categories.includes('targeting')) return;
    gtag('config', 'AW-853283675', { send_page_view: false });
    gtag('event', 'conversion', {
      send_to: 'AW-853283675/sDwoCL-Q6uEcENum8JYD',
      transaction_id: 'lead_' + contactId,
      user_data: { email: String(email).trim().toLowerCase() },
    });
  } catch {}
}

// Canvas exports a compact JPEG and removes camera metadata before any upload.
async function prepareRepairPhoto(file) {
  const url = URL.createObjectURL(file);
  try {
    const image = new Image();
    await new Promise((resolve, reject) => {
      image.onload = resolve;
      image.onerror = () => reject(new Error('We couldn’t read a photo. Please choose another JPG, PNG or WebP photo.'));
      image.src = url;
    });
    if (!image.naturalWidth || !image.naturalHeight) throw new Error('We couldn’t read a photo. Please choose another photo.');
    const canvas = document.createElement('canvas');
    let scale = Math.min(1, 1600 / Math.max(image.naturalWidth, image.naturalHeight));
    for (let attempt = 0; attempt < 4; attempt++) {
      canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
      canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
      const context = canvas.getContext('2d');
      context.fillStyle = '#fff';
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.drawImage(image, 0, 0, canvas.width, canvas.height);
      const photo = await new Promise(resolve => canvas.toBlob(resolve, 'image/jpeg', .82));
      if (photo && photo.size <= 650 * 1024) return photo;
      scale *= .75;
    }
    throw new Error('A photo is too large. Please choose a smaller photo.');
  } finally { URL.revokeObjectURL(url); }
}

const repairPhotoInput = document.querySelector('form[data-lead-form="repair"] input[type="file"]');
if (repairPhotoInput) {
  const selection = document.getElementById('repair-photo-selection');
  fetch('/api/repair-upload', {cache: 'no-store'})
    .then(response => response.ok ? response.json() : Promise.reject())
    .then(result => {
      repairPhotoInput.disabled = result.enabled !== true;
      if (repairPhotoInput.disabled) selection.textContent = 'Photo uploads are temporarily unavailable. Please use the email link below.';
    })
    .catch(() => { selection.textContent = 'Photo uploads are temporarily unavailable. Please use the email link below.'; });
}
