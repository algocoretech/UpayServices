(function () {
  function getCookie(name) {
    const match = document.cookie.match(new RegExp('(^|; )' + name + '=([^;]+)'));
    return match ? decodeURIComponent(match[2]) : '';
  }

  async function hydrateBranchesAndFaqs() {
    const branchesGrid = document.getElementById('contactBranchesGrid');
    const faqsWrap = document.getElementById('contactFaqsList');
    if (!branchesGrid && !faqsWrap) return;

    try {
      const res = await fetch('/api/branches/');
      if (!res.ok) throw new Error('Failed to load branches');
      const data = await res.json();

      if (branchesGrid) {
        branchesGrid.setAttribute('aria-busy', 'false');
        const branches = data.branches || [];
        if (!branches.length) {
          branchesGrid.innerHTML = '<div class="card"><p class="text-muted">Branch directory details will appear here once published in the Admin Panel.</p></div>';
        } else {
          const esc = window.UPAY.escHtml;
          branchesGrid.innerHTML = branches
            .map((b) => {
              const addrParts = [b.address_line, b.locality, b.city, b.state, b.pin_code].filter(Boolean).join(', ');
              return `
              <article class="card branch-card">
                ${
                  b.photo_url
                    ? `<div class="branch-media-box img-skeleton-wrap">
                         <img src="${esc(b.photo_url)}" alt="${esc(b.name)}" loading="lazy" decoding="async">
                         <span class="branch-status-tag"><span class="material-symbols-outlined" style="font-size:14px;" aria-hidden="true">check_circle</span>Authorized Centre</span>
                       </div>`
                    : ''
                }
                <div class="branch-card-body">
                  <div>
                    <h3 class="h3">${esc(b.name)}${b.code ? ` <small class="text-muted">(${esc(b.code)})</small>` : ''}</h3>
                    <p class="text-muted">${esc(addrParts)}</p>
                    ${
                      b.working_hours || b.public_contact_person
                        ? `<div class="branch-info-box">
                             ${b.working_hours ? `<div><strong>Hours:</strong> ${esc(b.working_hours)}${b.weekly_off ? ` (Closed: ${esc(b.weekly_off)})` : ''}</div>` : ''}
                             ${b.public_contact_person ? `<div><strong>Contact Person:</strong> ${esc(b.public_contact_person)}</div>` : ''}
                           </div>`
                        : ''
                    }
                  </div>
                  <div class="branch-actions-row">
                    ${b.map_url ? `<a class="btn btn-outline btn-sm" href="${esc(b.map_url)}" target="_blank" rel="noopener noreferrer">Map</a>` : ''}
                    ${b.phone ? `<a class="btn btn-primary btn-sm" href="tel:${esc(b.phone)}">Call</a>` : ''}
                    ${b.whatsapp ? `<a class="btn btn-secondary btn-sm" href="https://wa.me/${esc(b.whatsapp.replace(/\D/g, ''))}" target="_blank" rel="noopener noreferrer">WhatsApp</a>` : ''}
                  </div>
                </div>
              </article>`;
            })
            .join('');
          if (window.UPAY && window.UPAY.wireImageSkeletons) {
            window.UPAY.wireImageSkeletons(branchesGrid);
          }
        }
      }

      if (faqsWrap && data.faqs && data.faqs.length) {
        window.UPAY.renderFaqs(faqsWrap, data.faqs);
      }
    } catch (err) {
      if (branchesGrid) {
        branchesGrid.setAttribute('aria-busy', 'false');
        branchesGrid.innerHTML = '<div class="alert alert-error">Unable to load branch directory right now.</div>';
      }
    }
  }

  async function populateServiceCategories() {
    const select = document.getElementById('inquiryServiceCategory');
    if (!select) return;
    try {
      const res = await fetch('/api/services/');
      const data = await res.json();
      const cats = data.categories || [];
      cats.forEach((c) => {
        const opt = document.createElement('option');
        opt.value = c.id;
        opt.textContent = c.name;
        select.appendChild(opt);
      });
    } catch (err) {
      console.error(err);
    }
  }

  function initCaptchaRefresh() {
    const btn = document.getElementById('refreshCaptchaBtn');
    const wrap = document.getElementById('captchaSvgWrap');
    if (!btn || !wrap) return;
    const defaultLabel = btn.textContent;

    btn.addEventListener('click', async () => {
      if (btn.disabled) return;
      const previousSvg = wrap.innerHTML;
      btn.disabled = true;
      btn.textContent = 'Refreshing...';
      wrap.classList.add('is-optimistic-pending');
      wrap.setAttribute('aria-busy', 'true');

      try {
        const res = await fetch('/api/captcha/');
        if (!res.ok) throw new Error('Refresh failed');
        const data = await res.json();
        if (data.ok && data.svg) {
          wrap.innerHTML = data.svg;
        } else {
          throw new Error('Invalid CAPTCHA payload');
        }
      } catch (err) {
        wrap.innerHTML = previousSvg;
        const statusBox = document.getElementById('inquiryStatusBox');
        if (statusBox) {
          statusBox.className = 'alert alert-warning mt-4';
          statusBox.textContent = 'Could not refresh the verification code right now. Please try again.';
        }
      } finally {
        btn.disabled = false;
        btn.textContent = defaultLabel;
        wrap.classList.remove('is-optimistic-pending');
        wrap.setAttribute('aria-busy', 'false');
      }
    });
  }

  function initInquiryForm() {
    const form = document.getElementById('contactInquiryForm');
    if (!form) return;
    const statusBox = document.getElementById('inquiryStatusBox');
    const submitBtn = document.getElementById('inquirySubmitBtn');

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      if (form.dataset.submitting === '1') return;
      statusBox.className = 'alert hidden';
      statusBox.textContent = '';

      const payload = {
        full_name: document.getElementById('inquiryFullName').value.trim(),
        mobile_number: document.getElementById('inquiryMobile').value.replace(/\D/g, ''),
        email: document.getElementById('inquiryEmail').value.trim(),
        service_category_id: Number(document.getElementById('inquiryServiceCategory').value),
        message: document.getElementById('inquiryMessage').value.trim(),
        captcha_code: document.getElementById('inquiryCaptchaCode').value.trim(),
        privacy_consent: document.getElementById('inquiryPrivacyConsent').checked,
      };

      form.dataset.submitting = '1';
      if (submitBtn) submitBtn.disabled = true;
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 20000);
      if (window.UPAYLoading) {
        window.UPAYLoading.show({
          mode: 'common',
          title: 'Submitting Inquiry...',
          desc: 'Please wait while we securely record your inquiry.',
          refText: 'Contact Inquiry',
          onCancel: () => controller.abort(),
        });
      }
      try {
        const res = await fetch('/api/inquiries/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken'),
          },
          body: JSON.stringify(payload),
          signal: controller.signal,
        });
        const data = await res.json();
        if (res.ok && data.ok) {
          statusBox.className = 'alert alert-success';
          statusBox.innerHTML = `<strong>${window.UPAY.escHtml(data.message)}</strong><br>Reference ID: <code>${window.UPAY.escHtml(data.reference_id)}</code>`;
          form.reset();
          const refreshBtn = document.getElementById('refreshCaptchaBtn');
          if (refreshBtn) refreshBtn.click();
        } else {
          statusBox.className = 'alert alert-error';
          statusBox.textContent = data.message || 'We could not submit your inquiry. Please check the information and try again.';
        }
      } catch (err) {
        statusBox.className = 'alert alert-error';
        statusBox.textContent = err && err.name === 'AbortError'
          ? 'Inquiry submission timed out or was cancelled. Please try again.'
          : 'We could not submit your inquiry right now. Please try again.';
      } finally {
        clearTimeout(timeoutId);
        form.dataset.submitting = '0';
        if (submitBtn) submitBtn.disabled = false;
        if (window.UPAYLoading) window.UPAYLoading.hide();
      }
    });
  }

  document.addEventListener('DOMContentLoaded', () => {
    hydrateBranchesAndFaqs();
    populateServiceCategories();
    initCaptchaRefresh();
    initInquiryForm();
  });
})();
