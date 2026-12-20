(function () {
  function escHtml(str) {
    const div = document.createElement('div');
    div.textContent = str == null ? '' : String(str);
    return div.innerHTML;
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
        (faq, i) => `
      <div class="accordion-item ${i === 0 ? 'is-open' : ''}">
        <button type="button" class="accordion-trigger" aria-expanded="${i === 0 ? 'true' : 'false'}">
          <span>${escHtml(faq.question)}</span>
          <span class="material-symbols-outlined">expand_more</span>
        </button>
        <div class="accordion-panel">${escHtml(faq.answer)}</div>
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
            ? `<div class="hero-media"><img src="${escHtml(s.image_url)}" alt="${escHtml(s.title)}" ${idx === 0 ? '' : 'loading="lazy"'}></div>`
            : ''
        }
      </div>`
      )
      .join('');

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
    if (!services || !services.length) {
      container.innerHTML = '<div class="card"><p class="text-muted">No services are currently published in this category.</p></div>';
      return;
    }
    container.innerHTML = services
      .map((s) => {
        const detailHref = s.detail_page_url || (s.has_detail_page ? `/services/${encodeURIComponent(s.slug)}/` : '/contact/');
        const mediaHtml = s.image_url
          ? `<img src="${escHtml(s.image_url)}" alt="${escHtml(s.name)}" loading="lazy" style="width:100%;height:150px;object-fit:cover;border-radius:8px;margin-bottom:1rem;">`
          : `<span class="badge badge-primary mb-4"><span class="material-symbols-outlined" style="font-size:18px;">${escHtml(s.icon_name || 'description')}</span>${escHtml(s.category_name)}</span>`;
        return `
        <article class="card" data-category="${escHtml(s.category_slug)}">
          ${mediaHtml}
          <h3 class="h3">${escHtml(s.name)}</h3>
          <p class="text-muted">${escHtml(s.short_description)}</p>
          ${s.turnaround_note ? `<p class="mt-2"><small class="text-muted">${escHtml(s.turnaround_note)}</small></p>` : ''}
          <div class="mt-4">
            <a class="btn btn-outline btn-sm" href="${escHtml(detailHref)}">${escHtml(s.cta_label || 'Know More')}</a>
          </div>
        </article>`;
      })
      .join('');
  }

  async function hydrateHome() {
    const page = document.body.dataset.page;
    if (page !== 'home') return;
    try {
      const res = await fetch('/api/home/');
      if (!res.ok) throw new Error('Failed to load homepage data');
      const data = await res.json();

      if (data.hero_slides && data.hero_slides.length) {
        initHeroCarousel(data.hero_slides);
      }

      // Featured services + category tabs
      const tabsWrap = document.getElementById('homeServiceTabs');
      const servicesGrid = document.getElementById('homeFeaturedServices');
      const allServices = data.featured_services || [];
      if (tabsWrap && data.categories && data.categories.length) {
        const catButtons = data.categories
          .map(
            (c) =>
              `<button type="button" class="filter-pill" data-cat="${escHtml(c.slug)}">${escHtml(c.name)}</button>`
          )
          .join('');
        tabsWrap.innerHTML =
          `<button type="button" class="filter-pill is-active" data-cat="all">All Services</button>` + catButtons;
        tabsWrap.querySelectorAll('.filter-pill').forEach((pill) => {
          pill.addEventListener('click', () => {
            tabsWrap.querySelectorAll('.filter-pill').forEach((p) => p.classList.remove('is-active'));
            pill.classList.add('is-active');
            const cat = pill.dataset.cat;
            const filtered = cat === 'all' ? allServices : allServices.filter((s) => s.category_slug === cat);
            renderServiceCards(servicesGrid, filtered);
          });
        });
      }
      renderServiceCards(servicesGrid, allServices);

      // Notices
      const noticesWrap = document.getElementById('homeNoticesGrid');
      if (noticesWrap) {
        if (data.notices && data.notices.length) {
          noticesWrap.innerHTML = data.notices
            .map(
              (n) => `
            <article class="card">
              <div class="flex-row mb-4">
                <span class="badge badge-primary">${escHtml(n.label)}</span>
                ${n.status_label ? `<span class="badge badge-accent">${escHtml(n.status_label)}</span>` : ''}
              </div>
              <h3 class="h3">${escHtml(n.title)}</h3>
              <p class="text-muted">${escHtml(n.summary)}</p>
            </article>`
            )
            .join('');
        } else {
          noticesWrap.innerHTML = '<div class="card"><p class="text-muted">No active announcements at this time.</p></div>';
        }
      }

      // Offers
      const offersWrap = document.getElementById('homeOffersGrid');
      if (offersWrap) {
        if (data.offers && data.offers.length) {
          offersWrap.innerHTML = data.offers
            .map(
              (o) => `
            <article class="card">
              <span class="badge badge-accent mb-4">${escHtml(o.label)}</span>
              <h3 class="h3">${escHtml(o.title)}</h3>
              <p class="text-muted">${escHtml(o.description)}</p>
              ${o.validity_text ? `<p class="mt-2"><small class="text-muted">Validity: ${escHtml(o.validity_text)}</small></p>` : ''}
              ${o.cta_label ? `<div class="mt-4"><a class="btn btn-primary btn-sm" href="${escHtml(o.cta_url || '/contact/')}">${escHtml(o.cta_label)}</a></div>` : ''}
            </article>`
            )
            .join('');
        } else {
          offersWrap.innerHTML = '<div class="card"><p class="text-muted">No active offers at this time.</p></div>';
        }
      }

      // Testimonials (only published with consent; hide section if none)
      const testimonialsSection = document.getElementById('homeTestimonialsSection');
      const testimonialsWrap = document.getElementById('homeTestimonialsGrid');
      if (testimonialsWrap && data.testimonials && data.testimonials.length) {
        testimonialsWrap.innerHTML = data.testimonials
          .map(
            (t) => `
          <article class="card">
            <p>"${escHtml(t.quote)}"</p>
            <p class="mt-4"><strong>${escHtml(t.customer_name)}</strong>${t.location ? ` — <span class="text-muted">${escHtml(t.location)}</span>` : ''}</p>
          </article>`
          )
          .join('');
      } else if (testimonialsSection) {
        testimonialsSection.classList.add('hidden');
      }

      // FAQs
      const faqsWrap = document.getElementById('homeFaqsList');
      if (faqsWrap && data.faqs && data.faqs.length) {
        renderFaqs(faqsWrap, data.faqs);
      }
    } catch (err) {
      console.error(err);
    }
  }

  async function hydrateAbout() {
    if (document.body.dataset.page !== 'about') return;
    try {
      const res = await fetch('/api/about/');
      if (!res.ok) return;
      const data = await res.json();

      // Team (hide empty grids rather than displaying blank spaces per aboutuspage_content.pdf)
      const teamSection = document.getElementById('aboutTeamSection');
      const teamGrid = document.getElementById('aboutTeamGrid');
      if (teamGrid && data.team && data.team.length) {
        teamGrid.innerHTML = data.team
          .map(
            (m) => `
          <article class="card">
            ${m.photo_url ? `<img src="${escHtml(m.photo_url)}" alt="${escHtml(m.name)}" loading="lazy" style="width:100%;height:200px;object-fit:cover;border-radius:8px;margin-bottom:1rem;">` : ''}
            <h3 class="h3">${escHtml(m.name)}</h3>
            <p class="badge badge-primary mb-4">${escHtml(m.designation)}</p>
            ${m.short_bio ? `<p class="text-muted">${escHtml(m.short_bio)}</p>` : ''}
            ${m.linkedin_url ? `<div class="mt-4"><a class="btn btn-outline btn-sm" href="${escHtml(m.linkedin_url)}" target="_blank" rel="noopener noreferrer">LinkedIn</a></div>` : ''}
          </article>`
          )
          .join('');
      } else if (teamSection) {
        teamSection.classList.add('hidden');
      }

      // Registrations (only additional public-approved items from Admin Panel)
      const regSection = document.getElementById('aboutRegistrationsSection');
      const regGrid = document.getElementById('aboutRegistrationsGrid');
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

      // Verified Stats (additional Admin-managed metrics)
      const statsSection = document.getElementById('aboutStatsSection');
      const statsGrid = document.getElementById('aboutStatsGrid');
      if (statsGrid && data.stats && data.stats.length) {
        if (statsSection) statsSection.classList.remove('hidden');
        statsGrid.innerHTML = data.stats
          .map(
            (st) => `
          <div class="card">
            <div class="h2" style="color:var(--color-primary);margin-bottom:0.25rem;">${escHtml(st.value)}</div>
            <strong>${escHtml(st.label)}</strong>
            ${st.date_context ? `<p class="text-muted"><small>${escHtml(st.date_context)}</small></p>` : ''}
          </div>`
          )
          .join('');
      } else if (statsSection) {
        statsSection.classList.add('hidden');
      }

      // Gallery (hide if none)
      const gallerySection = document.getElementById('aboutGallerySection');
      const galleryGrid = document.getElementById('aboutGalleryGrid');
      if (galleryGrid && data.gallery && data.gallery.length) {
        galleryGrid.innerHTML = data.gallery
          .map(
            (g) => `
          <figure class="card" style="margin:0;">
            ${g.image_url ? `<img src="${escHtml(g.image_url)}" alt="${escHtml(g.title)}" loading="lazy" style="width:100%;height:200px;object-fit:cover;border-radius:8px;">` : ''}
            <figcaption class="mt-4">
              <strong>${escHtml(g.title)}</strong>
              ${g.caption ? `<p class="text-muted">${escHtml(g.caption)}</p>` : ''}
            </figcaption>
          </figure>`
          )
          .join('');
      } else if (gallerySection) {
        gallerySection.classList.add('hidden');
      }
    } catch (err) {
      console.error(err);
    }
  }

  async function hydrateServicesDirectory() {
    if (document.body.dataset.page !== 'services') return;
    const grid = document.getElementById('servicesCatalogGrid');
    const tabs = document.getElementById('servicesCategoryTabs');
    const searchInput = document.getElementById('serviceSearchInput');
    if (!grid) return;

    let currentCat = 'all';

    async function loadCatalog() {
      const q = searchInput ? searchInput.value.trim() : '';
      const params = new URLSearchParams();
      if (currentCat !== 'all') params.set('category', currentCat);
      if (q) params.set('q', q);

      grid.innerHTML = '<div class="card"><p class="text-muted">Loading services...</p></div>';
      try {
        const res = await fetch('/api/services/?' + params.toString());
        const data = await res.json();
        if (tabs && !tabs.dataset.bound && data.categories) {
          tabs.dataset.bound = '1';
          const catHtml = data.categories
            .map(
              (c) =>
                `<button type="button" class="filter-pill" data-cat="${escHtml(c.slug)}">${escHtml(c.name)} (${c.service_count})</button>`
            )
            .join('');
          tabs.innerHTML =
            `<button type="button" class="filter-pill is-active" data-cat="all">All Services</button>` + catHtml;
          tabs.querySelectorAll('.filter-pill').forEach((pill) => {
            pill.addEventListener('click', () => {
              tabs.querySelectorAll('.filter-pill').forEach((p) => p.classList.remove('is-active'));
              pill.classList.add('is-active');
              currentCat = pill.dataset.cat;
              loadCatalog();
            });
          });
        }
        renderServiceCards(grid, data.services || []);
      } catch (err) {
        grid.innerHTML = '<div class="alert alert-error">Unable to load services right now. Please try again later.</div>';
      }
    }

    if (searchInput) {
      let timer;
      searchInput.addEventListener('input', () => {
        clearTimeout(timer);
        timer = setTimeout(loadCatalog, 250);
      });
    }
    loadCatalog();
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

      resultBox.innerHTML = '';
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
                <div class="cert-preview-frame">
                  <img src="${activePreviewUrl}" alt="Certificate Preview for ${escHtml(c.certificate_number)}">
                </div>
                <div class="flex-row mt-4">
                  <button type="button" class="btn btn-primary btn-sm" data-cert-dl="png">Download PNG</button>
                  <button type="button" class="btn btn-secondary btn-sm" data-cert-dl="jpeg">Download JPEG</button>
                  <button type="button" class="btn btn-outline btn-sm" data-cert-dl="pdf">Download PDF</button>
                </div>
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
              <div><small class="text-muted">Recipient Name</small><div><strong>${escHtml(c.recipient_name)}</strong></div></div>
              <div><small class="text-muted">Certificate Type</small><div><strong>${escHtml(c.certificate_type)}</strong></div></div>
              ${c.role_or_designation ? `<div><small class="text-muted">Role / Designation</small><div><strong>${escHtml(c.role_or_designation)}</strong></div></div>` : ''}
              <div><small class="text-muted">Issuing Organization</small><div><strong>${escHtml(c.issuing_organization)}</strong></div></div>
              <div><small class="text-muted">Issue Date</small><div><strong>${escHtml(c.issue_date)}</strong></div></div>
            </div>
            ${previewHtml}
          </div>`;

        if (svgMarkup && window.UPAYCertExport) {
          resultBox.querySelectorAll('[data-cert-dl]').forEach((btn) => {
            btn.addEventListener('click', async () => {
              const fmt = btn.dataset.certDl;
              btn.disabled = true;
              try {
                await window.UPAYCertExport.downloadCertificate(svgMarkup, c.certificate_number, fmt);
              } catch (dlErr) {
                alert(dlErr.message || 'Unable to generate download.');
              } finally {
                btn.disabled = false;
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

  window.UPAY = { escHtml, renderFaqs };

  document.addEventListener('DOMContentLoaded', () => {
    initMobileNav();
    bindAccordions(document);
    hydrateHome();
    hydrateAbout();
    hydrateServicesDirectory();
    initCertificateVerify();
  });
})();
