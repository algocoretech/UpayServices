(function () {
  function getCookie(name) {
    const match = document.cookie.match(new RegExp('(^|; )' + name + '=([^;]+)'));
    return match ? decodeURIComponent(match[2]) : '';
  }

  function showError(el, msg) {
    if (!el) return;
    el.textContent = msg;
    el.classList.remove('hidden');
  }

  function clearError(el) {
    if (!el) return;
    el.textContent = '';
    el.classList.add('hidden');
  }

  // Flow A Step 1: Homepage Application Number form
  function initHomeTrackingForm() {
    const form = document.getElementById('homeTrackStep1Form');
    if (!form) return;
    const input = document.getElementById('homeAppNumberInput');
    const errBox = document.getElementById('homeTrackError');
    const submitBtn = form.querySelector('button[type="submit"]');

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      if (form.dataset.submitting === '1') return;
      clearError(errBox);
      const appNo = (input.value || '').trim();
      if (!appNo) {
        showError(errBox, 'Please enter your Application Number.');
        return;
      }

      form.dataset.submitting = '1';
      if (submitBtn) submitBtn.disabled = true;
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 20000);
      if (window.UPAYLoading) {
        window.UPAYLoading.show({
          mode: 'tracking',
          refText: `Ref: ${appNo.toUpperCase()}`,
          onCancel: () => controller.abort(),
        });
      }

      let navigating = false;
      try {
        const res = await fetch('/api/tracking/init/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken'),
          },
          body: JSON.stringify({ application_number: appNo }),
          signal: controller.signal,
        });
        const data = await res.json();
        if (data.redirect_url && (res.ok || data.outcome === 'locked')) {
          navigating = true;
          window.location.href = data.redirect_url;
          return;
        }
        showError(errBox, data.message || 'Please check your Application Number and try again.');
      } catch (err) {
        const msg = err && err.name === 'AbortError'
          ? 'Verification request timed out or was cancelled. Please try again.'
          : 'Unable to verify right now. Please try again.';
        showError(errBox, msg);
      } finally {
        clearTimeout(timeoutId);
        form.dataset.submitting = '0';
        if (submitBtn) submitBtn.disabled = false;
        if (!navigating && window.UPAYLoading) {
          window.UPAYLoading.hide();
        }
      }
    });
  }

  // Flow A Step 2 (locked) & Flow B (both editable) shared submission
  function initVerificationForm() {
    const form = document.getElementById('trackingVerifyForm');
    if (!form) return;
    const flow = form.dataset.flow || 'flow_b';
    const appInput = document.getElementById('trackAppNumberInput');
    const mobileInput = document.getElementById('trackMobileInput');
    const consentCheck = document.getElementById('trackConsentCheck');
    const errBox = document.getElementById('trackVerifyError');
    const submitBtn = document.getElementById('trackVerifySubmitBtn');

    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      if (form.dataset.submitting === '1') return;
      clearError(errBox);

      const mobile = (mobileInput.value || '').replace(/\D/g, '');
      if (!/^[6-9]\d{9}$/.test(mobile)) {
        showError(errBox, 'Please enter a valid 10-digit mobile number.');
        return;
      }
      if (consentCheck && !consentCheck.checked) {
        showError(errBox, 'Please confirm that you are the applicant or an authorised representative.');
        return;
      }

      const payload = {
        flow,
        mobile_number: mobile,
        consent: consentCheck ? consentCheck.checked : true,
      };
      let displayRef = '';
      if (flow !== 'flow_a' && appInput) {
        const appNo = (appInput.value || '').trim();
        if (!appNo) {
          showError(errBox, 'Please enter your Application Number.');
          return;
        }
        payload.application_number = appNo;
        displayRef = appNo.toUpperCase();
      } else {
        const lockedEl = document.getElementById('lockedAppNumber');
        if (lockedEl && lockedEl.value) displayRef = lockedEl.value.trim().toUpperCase();
      }

      form.dataset.submitting = '1';
      if (submitBtn) submitBtn.disabled = true;
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), 20000);
      if (window.UPAYLoading) {
        window.UPAYLoading.show({
          mode: 'tracking',
          refText: displayRef ? `Ref: ${displayRef}` : 'Verifying application',
          onCancel: () => controller.abort(),
        });
      }

      let navigating = false;
      try {
        const res = await fetch('/api/tracking/verify/', {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken'),
          },
          body: JSON.stringify(payload),
          signal: controller.signal,
        });
        const data = await res.json();
        if (data.redirect_url && (res.ok || data.outcome === 'locked' || data.outcome === 'no_match')) {
          navigating = true;
          window.location.href = data.redirect_url;
          return;
        }
        showError(errBox, data.message || 'We could not verify the details. Please check the information and try again.');
      } catch (err) {
        const msg = err && err.name === 'AbortError'
          ? 'Verification request timed out or was cancelled. Please try again.'
          : 'Verification service is temporarily unavailable. Please try again.';
        showError(errBox, msg);
      } finally {
        clearTimeout(timeoutId);
        form.dataset.submitting = '0';
        if (submitBtn) submitBtn.disabled = false;
        if (!navigating && window.UPAYLoading) {
          window.UPAYLoading.hide();
        }
      }
    });
  }

  // Server-provided expiry timestamp countdown on Lockout page
  function initLockoutCountdown() {
    const el = document.getElementById('lockoutCountdown');
    if (!el) return;
    const expiryIso = el.dataset.lockedUntil;
    if (!expiryIso) return;
    const expiryMs = Date.parse(expiryIso);

    function tick() {
      const diff = Math.max(0, expiryMs - Date.now());
      if (diff <= 0) {
        el.textContent = '00:00';
        const retryWrap = document.getElementById('lockoutExpiredAction');
        if (retryWrap) retryWrap.classList.remove('hidden');
        return;
      }
      const totalSec = Math.floor(diff / 1000);
      const hrs = Math.floor(totalSec / 3600);
      const mins = Math.floor((totalSec % 3600) / 60);
      const secs = totalSec % 60;
      if (hrs > 0) {
        el.textContent = `${hrs} hrs ${String(mins).padStart(2, '0')} mins ${String(secs).padStart(2, '0')} secs`;
      } else {
        el.textContent = `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
      }
      setTimeout(tick, 1000);
    }

    tick();
  }

  document.addEventListener('DOMContentLoaded', () => {
    const mobileEl = document.getElementById('trackMobileInput');
    const counterEl = document.getElementById('trackMobileCounter');
    if (mobileEl && counterEl) {
      const updateCounter = () => {
        const len = (mobileEl.value || '').replace(/\D/g, '').length;
        counterEl.textContent = `${len} / 10 digits`;
      };
      mobileEl.addEventListener('input', updateCounter);
      updateCounter();
    }
    initHomeTrackingForm();
    initVerificationForm();
    initLockoutCountdown();
  });
})();
