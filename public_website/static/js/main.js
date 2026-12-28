(function () {
  function escHtml(str) {
    const div = document.createElement('div');
    div.textContent = str == null ? '' : String(str);
    return div.innerHTML;
  }

  function wireImageSkeletons(root) {
    const scope = root || document;
    scope.querySelectorAll('.img-skeleton-wrap img').forEach((img) => {
      const wrap = img.closest('.img-skeleton-wrap');
      if (!wrap) return;
      if (img.complete) {
        wrap.classList.add(img.naturalWidth > 0 ? 'is-loaded' : 'is-error');
        return;
      }
      img.addEventListener('load', () => wrap.classList.add('is-loaded'), { once: true });
      img.addEventListener('error', () => wrap.classList.add('is-error'), { once: true });
    });
  }

  function renderServiceSkeletons(container, count) {
    if (!container) return;
    const n = count || 3;
    container.setAttribute('aria-busy', 'true');
    container.innerHTML = Array.from({ length: n })
      .map(
        () => `
        <div class="card skeleton-card" aria-hidden="true">
          <div class="skeleton-block skeleton-media"></div>
          <div class="skeleton-block skeleton-line is-title"></div>
          <div class="skeleton-block skeleton-line"></div>
          <div class="skeleton-block skeleton-line is-short"></div>
          <div class="skeleton-block skeleton-btn"></div>
        </div>`
      )
      .join('');
  }

  function initBackToTop() {
    const btn = document.getElementById('backToTopBtn');
    if (!btn) return;

    const toggleVisibility = () => {
      const shouldShow = window.scrollY > 360;
      btn.hidden = false;
      btn.classList.toggle('is-visible', shouldShow);
      btn.setAttribute('aria-hidden', String(!shouldShow));
      btn.tabIndex = shouldShow ? 0 : -1;
    };

    window.addEventListener('scroll', toggleVisibility, { passive: true });
    toggleVisibility();

    btn.addEventListener('click', () => {
      const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      window.scrollTo({
        top: 0,
        behavior: reduced ? 'auto' : 'smooth',
      });
    });
  }

  function initMobileNav() {
    const btn = document.getElementById('mobileMenuBtn');
    const drawer = document.getElementById('mobileDrawer');
    if (!btn || !drawer) return;
    btn.addEventListener('click', () => {
      const open = drawer.classList.toggle('is-open');
      btn.setAttribute('aria-expanded', String(open));
    });
  }

  function bindAccordions(root) {
    (root || document).querySelectorAll('.accordion-trigger').forEach((trigger) => {
      trigger.addEventListener('click', () => {
        const item = trigger.closest('.accordion-item');
        if (!item) return;
        const isOpen = item.classList.toggle('is-open');
        trigger.setAttribute('aria-expanded', String(isOpen));
      });
    });
  }

  function renderFaqs(container, faqs) {
    if (!container) return;
    if (!faqs || !faqs.length) {
      container.innerHTML = '<p class="text-muted">No FAQs are currently published.</p>';
      return;
    }
    container.innerHTML = faqs
      .map(
        (faq) => `
      <div class="accordion-item">
        <button type="button" class="accordion-trigger" aria-expanded="false">
          <span>${escHtml(faq.question)}</span>
          <span class="faq-plus-icon" aria-hidden="true"></span>
        </button>
        <div class="accordion-panel">
          <div class="accordion-panel-inner">
            <div class="accordion-panel-body">${escHtml(faq.answer)}</div>
          </div>
        </div>
      </div>`
      )
      .join('');
    bindAccordions(container);
  }

  function initHeroCarousel(slides) {
    const track = document.getElementById('heroSlidesTrack');
    const dotsWrap = document.getElementById('heroDots');
    const controlsWrap = document.getElementById('heroControls');
    if (!track || !slides || !slides.length) return;
    if (controlsWrap) {
      controlsWrap.classList.toggle('hidden', slides.length <= 1);
    }

    track.innerHTML = slides
      .map(
        (s, idx) => `
      <div class="hero-slide ${idx === 0 ? 'is-active' : ''}" data-slide="${idx}">
        <div>
          <h${idx === 0 ? '1' : '2'} class="h1">${escHtml(s.title)}</h${idx === 0 ? '1' : '2'}>
          <p>${escHtml(s.description)}</p>
          <div class="flex-row mt-6">
            ${s.cta_label ? `<a class="btn btn-light" href="${escHtml(s.cta_url || '/services/')}">${escHtml(s.cta_label)}</a>` : ''}
            ${s.secondary_cta_label ? `<a class="btn btn-ghost-light" href="${escHtml(s.secondary_cta_url || '/track/')}">${escHtml(s.secondary_cta_label)}</a>` : ''}
          </div>
        </div>
        ${
          s.image_url
            ? `<div class="hero-media img-skeleton-wrap"><img src="${escHtml(s.image_url)}" alt="${escHtml(s.title)}" loading="${idx === 0 ? 'eager' : 'lazy'}" decoding="async"></div>`
            : ''
        }
      </div>`
      )
      .join('');
    wireImageSkeletons(track);

    if (dotsWrap) {
      dotsWrap.innerHTML = slides
        .map(
          (_, idx) =>
            `<button type="button" class="hero-dot ${idx === 0 ? 'is-active' : ''}" aria-label="Slide ${idx + 1}" data-dot="${idx}"></button>`
        )
        .join('');
    }

    let current = 0;
    const showSlide = (idx) => {
      const items = track.querySelectorAll('.hero-slide');
      const dots = dotsWrap ? dotsWrap.querySelectorAll('.hero-dot') : [];
      if (!items.length) return;
      current = (idx + items.length) % items.length;
      items.forEach((el, i) => el.classList.toggle('is-active', i === current));
      dots.forEach((el, i) => el.classList.toggle('is-active', i === current));
    };

    const prevBtn = document.getElementById('heroPrevBtn');
    const nextBtn = document.getElementById('heroNextBtn');
    if (prevBtn) prevBtn.addEventListener('click', () => showSlide(current - 1));
    if (nextBtn) nextBtn.addEventListener('click', () => showSlide(current + 1));
    if (dotsWrap) {
      dotsWrap.querySelectorAll('.hero-dot').forEach((d) => {
        d.addEventListener('click', () => showSlide(Number(d.dataset.dot)));
      });
    }
  }

  function renderServiceCards(container, services) {
    if (!container) return;
    container.setAttribute('aria-busy', 'false');
    if (!services || !services.length) {
      container.innerHTML = '<div class="card"><p class="text-muted">No services are currently published in this category.</p></div>';
      return;
    }
    container.innerHTML = services
      .map((s) => {
        const detailHref = s.detail_page_url || `/services/${encodeURIComponent(s.slug)}/`;
        const mediaHtml = s.image_url
          ? `<div class="service-media-box img-skeleton-wrap"><img src="${escHtml(s.image_url)}" alt="${escHtml(s.name)}" loading="lazy" decoding="async"></div>`
          : `<div class="flex-row mb-4" style="justify-content:space-between;">
               <div class="icon-tile icon-tile--blue" style="margin-bottom:0;"><span class="material-symbols-outlined" aria-hidden="true">${escHtml(s.icon_name || 'description')}</span></div>
               <span class="badge badge-primary">${escHtml(s.category_name)}</span>
             </div>`;
        return `
        <article class="card service-card" data-category="${escHtml(s.category_slug)}">
          <div>
            ${mediaHtml}
            ${s.image_url ? `<span class="badge badge-primary mb-2">${escHtml(s.category_name)}</span>` : ''}
            <h3 class="h3">${escHtml(s.name)}</h3>
            <p class="text-muted">${escHtml(s.short_description)}</p>
            ${s.turnaround_note ? `<p class="mt-2"><small class="text-muted">${escHtml(s.turnaround_note)}</small></p>` : ''}
          </div>
          <div class="card-footer-meta mt-4">
            <a class="btn btn-outline btn-sm" href="${escHtml(detailHref)}">${escHtml(s.cta_label || 'Know More')}</a>
          </div>
        </article>`;
      })
      .join('');
    wireImageSkeletons(container);
  }

  async function hydrateHome() {
    const page = document.body.dataset.page;
    if (page !== 'home') return;

    const tabsWrap = document.getElementById('homeServiceTabs');
    const servicesGrid = document.getElementById('homeFeaturedServices');
    const noticesWrap = document.getElementById('homeNoticesGrid');
    const offersWrap = document.getElementById('homeOffersGrid');
    const testimonialsSection = document.getElementById('homeTestimonialsSection');
    const testimonialsWrap = document.getElementById('homeTestimonialsGrid');

    try {
      const res = await fetch('/api/home/');
      if (!res.ok) throw new Error('Failed to load homepage data');
      const data = await res.json();

      if (data.hero_slides && data.hero_slides.length) {
        initHeroCarousel(data.hero_slides);
      }

      const allServices = data.featured_services || [];
      if (tabsWrap) {
        tabsWrap.setAttribute('aria-busy', 'false');
        if (data.categories && data.categories.length) {
          const catButtons = data.categories
            .map(
              (c) =>
                `<button type="button" class="filter-pill" aria-pressed="false" data-cat="${escHtml(c.slug)}">${escHtml(c.name)}</button>`
            )
            .join('');
          tabsWrap.innerHTML =
            `<button type="button" class="filter-pill is-active" aria-pressed="true" data-cat="all">All Services</button>` + catButtons;
          tabsWrap.querySelectorAll('.filter-pill').forEach((pill) => {
            pill.addEventListener('click', () => {
              tabsWrap.querySelectorAll('.filter-pill').forEach((p) => {
                p.classList.remove('is-active');
                p.setAttribute('aria-pressed', 'false');
              });
              pill.classList.add('is-active');
              pill.setAttribute('aria-pressed', 'true');
              const cat = pill.dataset.cat;
              const filtered = cat === 'all' ? allServices : allServices.filter((s) => s.category_slug === cat);
              renderServiceCards(servicesGrid, filtered);
            });
          });
        } else {
          tabsWrap.innerHTML = '';
        }
      }
      renderServiceCards(servicesGrid, allServices);

      if (noticesWrap) {
        noticesWrap.setAttribute('aria-busy', 'false');
        if (data.notices && data.notices.length) {
          noticesWrap.innerHTML = data.notices
            .map(
              (n) => `
            <article class="card card-hover accent-card accent-card--blue">
              <div class="flex-row mb-4" style="justify-content:space-between;">
                <span class="badge badge-primary">${escHtml(n.label)}</span>
                ${n.status_label ? `<span class="badge badge-accent">${escHtml(n.status_label)}</span>` : ''}
              </div>
              <h3 class="h3">${escHtml(n.title)}</h3>
              <p class="text-muted" style="margin-bottom:0;">${escHtml(n.summary)}</p>
            </article>`
            )
            .join('');
        } else {
          noticesWrap.innerHTML = '<div class="card"><p class="text-muted">No active announcements at this time.</p></div>';
        }
      }

      if (offersWrap) {
        offersWrap.setAttribute('aria-busy', 'false');
        if (data.offers && data.offers.length) {
          offersWrap.innerHTML = data.offers
            .map(
              (o) => `
            <article class="card card-hover offer-card">
              <span class="offer-ribbon">${escHtml(o.label)}</span>
              <div>
                <h3 class="h3" style="padding-right:4.5rem;">${escHtml(o.title)}</h3>
                <p class="text-muted">${escHtml(o.description)}</p>
                ${o.validity_text ? `<div class="surface-subcard mt-2" style="padding:0.55rem 0.85rem;"><small class="text-muted">Validity: ${escHtml(o.validity_text)}</small></div>` : ''}
              </div>
              ${o.cta_label ? `<div class="mt-4"><a class="btn btn-primary btn-sm" href="${escHtml(o.cta_url || '/contact/')}">${escHtml(o.cta_label)}</a></div>` : ''}
            </article>`
            )
            .join('');
        } else {
          offersWrap.innerHTML = '<div class="card"><p class="text-muted">No active offers at this time.</p></div>';
        }
      }

      if (testimonialsWrap) {
        testimonialsWrap.setAttribute('aria-busy', 'false');
      }
      if (testimonialsWrap && data.testimonials && data.testimonials.length) {
        testimonialsWrap.innerHTML = data.testimonials
          .map(
            (t) => `
          <article class="card accent-card accent-card--green">
            <div class="icon-tile icon-tile--green" style="width:36px;height:36px;"><span class="material-symbols-outlined" style="font-size:18px;" aria-hidden="true">format_quote</span></div>
            <p>"${escHtml(t.quote)}"</p>
            <div class="card-footer-meta">
              <strong>${escHtml(t.customer_name)}</strong>
              ${t.location ? `<span class="text-muted">${escHtml(t.location)}</span>` : ''}
            </div>
          </article>`
          )
          .join('');
      } else if (testimonialsSection) {
        testimonialsSection.classList.add('hidden');
      }

      const faqsWrap = document.getElementById('homeFaqsList');
      if (faqsWrap && data.faqs && data.faqs.length) {
        renderFaqs(faqsWrap, data.faqs);
      }
    } catch (err) {
      console.error(err);
      if (tabsWrap) {
        tabsWrap.setAttribute('aria-busy', 'false');
        tabsWrap.innerHTML = '';
      }
      if (servicesGrid) {
        servicesGrid.setAttribute('aria-busy', 'false');
        servicesGrid.innerHTML = '<div class="alert alert-error">Unable to load featured services right now.</div>';
      }
      if (noticesWrap) {
        noticesWrap.setAttribute('aria-busy', 'false');
        noticesWrap.innerHTML = '<div class="card"><p class="text-muted">Announcements are currently unavailable.</p></div>';
      }
      if (offersWrap) {
        offersWrap.setAttribute('aria-busy', 'false');
        offersWrap.innerHTML = '<div class="card"><p class="text-muted">Offers are currently unavailable.</p></div>';
      }
      if (testimonialsSection) {
        testimonialsSection.classList.add('hidden');
      }
    }
  }

  async function hydrateAbout() {
    if (document.body.dataset.page !== 'about') return;
    const teamSection = document.getElementById('aboutTeamSection');
    const teamGrid = document.getElementById('aboutTeamGrid');
    const regSection = document.getElementById('aboutRegistrationsSection');
    const regGrid = document.getElementById('aboutRegistrationsGrid');
    const statsSection = document.getElementById('aboutStatsSection');
    const statsGrid = document.getElementById('aboutStatsGrid');
    const gallerySection = document.getElementById('aboutGallerySection');
    const galleryGrid = document.getElementById('aboutGalleryGrid');

    try {
      const res = await fetch('/api/about/');
      if (!res.ok) throw new Error('Failed to load about data');
      const data = await res.json();

      if (teamGrid) teamGrid.setAttribute('aria-busy', 'false');
      if (teamGrid && data.team && data.team.length) {
        teamGrid.innerHTML = data.team
          .map(
            (m) => `
          <article class="card card-hover">
            ${m.photo_url ? `<div class="team-media-box img-skeleton-wrap"><img src="${escHtml(m.photo_url)}" alt="${escHtml(m.name)}" loading="lazy" decoding="async"></div>` : ''}
            <h3 class="h3">${escHtml(m.name)}</h3>
            <p class="badge badge-primary mb-4">${escHtml(m.designation)}</p>
            ${m.short_bio ? `<p class="text-muted">${escHtml(m.short_bio)}</p>` : ''}
            ${m.linkedin_url ? `<div class="mt-4"><a class="btn btn-outline btn-sm" href="${escHtml(m.linkedin_url)}" target="_blank" rel="noopener noreferrer">LinkedIn</a></div>` : ''}
          </article>`
          )
          .join('');
        wireImageSkeletons(teamGrid);
      } else if (teamSection) {
        teamSection.classList.add('hidden');
      }

      if (regGrid && data.registrations && data.registrations.length) {
        if (regSection) regSection.classList.remove('hidden');
        regGrid.innerHTML = data.registrations
          .map(
            (r) => `
          <article class="card">
            <h3 class="h3">${escHtml(r.name)}</h3>
            <p class="text-muted">Issuing Authority: ${escHtml(r.issuing_authority)}</p>
            ${r.registration_number ? `<p class="mt-2"><strong>Number:</strong> ${escHtml(r.registration_number)}</p>` : ''}
            ${r.status_label ? `<span class="badge badge-success mt-2">${escHtml(r.status_label)}</span>` : ''}
            ${r.document_link ? `<div class="mt-4"><a class="btn btn-outline btn-sm" href="${escHtml(r.document_link)}" target="_blank" rel="noopener noreferrer">View Document</a></div>` : ''}
          </article>`
          )
          .join('');
      } else if (regSection) {
        regSection.classList.add('hidden');
      }

      if (statsGrid && data.stats && data.stats.length) {
        if (statsSection) statsSection.classList.remove('hidden');
        statsGrid.innerHTML = data.stats
          .map(
            (st) => `
          <div class="footprint-card">
            <div class="footprint-value">${escHtml(st.value)}</div>
            <div class="footprint-sublabel">${escHtml(st.label)}</div>
            ${st.date_context ? `<p class="footprint-desc">${escHtml(st.date_context)}</p>` : ''}
          </div>`
          )
          .join('');
      } else if (statsSection) {
        statsSection.classList.add('hidden');
      }

      if (galleryGrid) galleryGrid.setAttribute('aria-busy', 'false');
      if (galleryGrid && data.gallery && data.gallery.length) {
        galleryGrid.innerHTML = data.gallery
          .map(
            (g) => `
          <figure class="card card-hover" style="margin:0;">
            ${g.image_url ? `<div class="gallery-media-box img-skeleton-wrap"><img src="${escHtml(g.image_url)}" alt="${escHtml(g.title)}" loading="lazy" decoding="async"></div>` : ''}
            <figcaption class="mt-2">
              <strong>${escHtml(g.title)}</strong>
              ${g.caption ? `<p class="text-muted" style="margin-bottom:0;">${escHtml(g.caption)}</p>` : ''}
            </figcaption>
          </figure>`
          )
          .join('');
        wireImageSkeletons(galleryGrid);
      } else if (gallerySection) {
        gallerySection.classList.add('hidden');
      }
    } catch (err) {
      console.error(err);
      if (teamSection) teamSection.classList.add('hidden');
      if (gallerySection) gallerySection.classList.add('hidden');
    }
  }

  async function hydrateServicesDirectory() {
    if (document.body.dataset.page !== 'services') return;
    const grid = document.getElementById('servicesCatalogGrid');
    const tabs = document.getElementById('servicesCategoryTabs');
    const searchInput = document.getElementById('serviceSearchInput');
    if (!grid) return;

    let currentCat = 'all';
    let confirmedCat = 'all';
    let activeController = null;

    function syncTabPills(activeSlug, busySlug) {
      if (!tabs) return;
      tabs.querySelectorAll('.filter-pill').forEach((p) => {
        const isAct = p.dataset.cat === activeSlug;
        p.classList.toggle('is-active', isAct);
        p.setAttribute('aria-pressed', String(isAct));
        if (busySlug && p.dataset.cat === busySlug) {
          p.setAttribute('aria-busy', 'true');
        } else {
          p.removeAttribute('aria-busy');
        }
      });
    }

    async function loadCatalog(nextCatOverride) {
      const targetCat = nextCatOverride != null ? nextCatOverride : currentCat;
      const previousCat = confirmedCat;
      currentCat = targetCat;

      if (activeController) activeController.abort();
      activeController = new AbortController();

      const q = searchInput ? searchInput.value.trim() : '';
      const params = new URLSearchParams();
      if (targetCat !== 'all') params.set('category', targetCat);
      if (q) params.set('q', q);

      if (tabs && tabs.dataset.bound === '1') {
        syncTabPills(targetCat, targetCat);
      }
      renderServiceSkeletons(grid, 6);

      try {
        const res = await fetch('/api/services/?' + params.toString(), {
          signal: activeController.signal,
        });
        if (!res.ok) throw new Error('Unable to load services');
        const data = await res.json();

        confirmedCat = targetCat;

        if (tabs && !tabs.dataset.bound && data.categories) {
          tabs.dataset.bound = '1';
          tabs.setAttribute('aria-busy', 'false');
          const catHtml = data.categories
            .map(
              (c) =>
                `<button type="button" class="filter-pill" aria-pressed="false" data-cat="${escHtml(c.slug)}">${escHtml(c.name)} (${c.service_count})</button>`
            )
            .join('');
          tabs.innerHTML =
            `<button type="button" class="filter-pill is-active" aria-pressed="true" data-cat="all">All Services</button>` + catHtml;
          tabs.querySelectorAll('.filter-pill').forEach((pill) => {
            pill.addEventListener('click', () => {
              const clickedCat = pill.dataset.cat;
              if (clickedCat === currentCat && grid.getAttribute('aria-busy') !== 'true') return;
              loadCatalog(clickedCat);
            });
          });
        } else if (tabs) {
          syncTabPills(confirmedCat, null);
        }

        renderServiceCards(grid, data.services || []);
      } catch (err) {
        if (err && err.name === 'AbortError') return;
        // Optimistic UI rollback on failure
        currentCat = previousCat;
        if (tabs) {
          tabs.setAttribute('aria-busy', 'false');
          syncTabPills(previousCat, null);
        }
        grid.setAttribute('aria-busy', 'false');
        grid.innerHTML = `
          <div class="alert alert-error">
            <div>Unable to load services right now. Please try again.</div>
            <button type="button" id="servicesRetryBtn" class="btn btn-outline btn-sm mt-2">Retry</button>
          </div>`;
        const retryBtn = document.getElementById('servicesRetryBtn');
        if (retryBtn) {
          retryBtn.addEventListener('click', () => loadCatalog(targetCat));
        }
      }
    }

    if (searchInput) {
      let timer;
      searchInput.addEventListener('input', () => {
        clearTimeout(timer);
        timer = setTimeout(() => loadCatalog(currentCat), 250);
      });
    }
    loadCatalog('all');
  }

  function initCertificateVerify() {
    const form = document.getElementById('certVerifyForm');
    if (!form) return;
    const input = document.getElementById('certNumberInput');
    const resultBox = document.getElementById('certResultBox');
    const submitBtn = document.getElementById('certVerifySubmitBtn') || form.querySelector('button[type="submit"]');
    let activePreviewUrl = null;

    async function runVerification(rawNumber) {
      if (form.dataset.submitting === '1') return;
      const val = (rawNumber || '').trim();
      if (!val) return;

      if (activePreviewUrl) {
        URL.revokeObjectURL(activePreviewUrl);
        activePreviewUrl = null;
      }

      form.dataset.submitting = '1';
      if (submitBtn) submitBtn.disabled = true;
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 20000);
      if (window.UPAYLoading) {
        window.UPAYLoading.show({
          mode: 'certificate',
          refText: `Cert ID: ${val.toUpperCase()}`,
          onCancel: () => controller.abort(),
        });
      }

      resultBox.innerHTML = `
        <div class="card skeleton-card" aria-busy="true" aria-hidden="true">
          <div class="skeleton-block skeleton-badge"></div>
          <div class="skeleton-block skeleton-line is-title"></div>
          <div class="skeleton-block skeleton-line"></div>
          <div class="skeleton-block skeleton-media"></div>
        </div>`;

      try {
        const res = await fetch('/api/certificates/verify/?number=' + encodeURIComponent(val), {
          signal: controller.signal,
        });
        const data = await res.json();
        if (!res.ok || !data.ok) {
          resultBox.innerHTML = `<div class="alert alert-warning">${escHtml(data.message || 'No matching certificate found.')}</div>`;
          return;
        }
        const c = data.certificate;
        const isValid = c.status === 'valid';
        const badgeCls = isValid ? 'badge-success' : 'badge-error';

        let svgMarkup = '';
        let previewHtml = '';
        if (isValid) {
          const prevRes = await fetch('/api/certificates/preview/?number=' + encodeURIComponent(c.certificate_number), {
            signal: controller.signal,
          });
          if (prevRes.ok) {
            svgMarkup = await prevRes.text();
            const svgBlob = new Blob([svgMarkup], { type: 'image/svg+xml;charset=utf-8' });
            activePreviewUrl = URL.createObjectURL(svgBlob);
            previewHtml = `
              <div class="mt-6">
                <div class="cert-preview-frame img-skeleton-wrap">
                  <img src="${activePreviewUrl}" alt="Certificate Preview for ${escHtml(c.certificate_number)}" decoding="async">
                </div>
                <div class="flex-row mt-4">
                  <button type="button" class="btn btn-primary btn-sm" data-cert-dl="png">Download PNG</button>
                  <button type="button" class="btn btn-secondary btn-sm" data-cert-dl="jpeg">Download JPEG</button>
                  <button type="button" class="btn btn-outline btn-sm" data-cert-dl="pdf">Download PDF</button>
                </div>
                <div id="certDownloadStatus" class="alert alert-error mt-4 hidden" role="alert"></div>
              </div>`;
          }
        } else {
          previewHtml = `
            <div class="alert alert-error mt-4">
              This certificate is marked as REVOKED. Preview and download are disabled.
            </div>`;
        }

        resultBox.innerHTML = `
          <div class="card">
            <span class="badge ${badgeCls} mb-4">${escHtml(c.status.toUpperCase())}</span>
            <h3 class="h3">${escHtml(c.certificate_number)}</h3>
            <div class="grid grid-2 mt-4">
              <div class="dossier-field"><span class="dossier-label">Recipient Name</span><strong>${escHtml(c.recipient_name)}</strong></div>
              <div class="dossier-field"><span class="dossier-label">Certificate Type</span><strong>${escHtml(c.certificate_type)}</strong></div>
              ${c.role_or_designation ? `<div class="dossier-field"><span class="dossier-label">Role / Designation</span><strong>${escHtml(c.role_or_designation)}</strong></div>` : ''}
              <div class="dossier-field"><span class="dossier-label">Issuing Organization</span><strong>${escHtml(c.issuing_organization)}</strong></div>
              <div class="dossier-field"><span class="dossier-label">Issue Date</span><strong>${escHtml(c.issue_date)}</strong></div>
            </div>
            ${previewHtml}
          </div>`;
        wireImageSkeletons(resultBox);

        if (svgMarkup && window.UPAYCertExport) {
          const allDlBtns = Array.from(resultBox.querySelectorAll('[data-cert-dl]'));
          const dlErrBox = document.getElementById('certDownloadStatus');
          allDlBtns.forEach((btn) => {
            const defaultLabel = btn.textContent;
            btn.addEventListener('click', async () => {
              const fmt = btn.dataset.certDl;
              if (dlErrBox) {
                dlErrBox.classList.add('hidden');
                dlErrBox.textContent = '';
              }
              allDlBtns.forEach((b) => { b.disabled = true; });
              btn.textContent = `Preparing ${fmt.toUpperCase()}...`;
              try {
                await window.UPAYCertExport.downloadCertificate(svgMarkup, c.certificate_number, fmt);
              } catch (dlErr) {
                if (dlErrBox) {
                  dlErrBox.textContent = dlErr.message || 'Unable to generate download.';
                  dlErrBox.classList.remove('hidden');
                }
              } finally {
                btn.textContent = defaultLabel;
                allDlBtns.forEach((b) => { b.disabled = false; });
              }
            });
          });
        }
      } catch (err) {
        const msg = err && err.name === 'AbortError'
          ? 'Certificate verification timed out or was cancelled. Please try again.'
          : 'Verification service unavailable. Please try again.';
        resultBox.innerHTML = `<div class="alert alert-error">${escHtml(msg)}</div>`;
      } finally {
        clearTimeout(timeoutId);
        form.dataset.submitting = '0';
        if (submitBtn) submitBtn.disabled = false;
        if (window.UPAYLoading) window.UPAYLoading.hide();
      }
    }

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      await runVerification(input.value);
    });

    const queryNumber = new URLSearchParams(window.location.search).get('number');
    if (queryNumber && queryNumber.trim()) {
      input.value = queryNumber.trim();
      runVerification(input.value);
    }
  }

  window.UPAY = { escHtml, renderFaqs, wireImageSkeletons };

  document.addEventListener('DOMContentLoaded', () => {
    wireImageSkeletons(document);
    initMobileNav();
    initBackToTop();
    bindAccordions(document);
    hydrateHome();
    hydrateAbout();
    hydrateServicesDirectory();
    initCertificateVerify();
  });
})();
