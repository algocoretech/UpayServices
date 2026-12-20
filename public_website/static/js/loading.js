(function () {
  const MODE_PRESETS = {
    tracking: {
      headerIcon: 'fact_check',
      headerLabel: 'Application Tracking',
      centerIcon: 'search_check',
      badge: 'Checking Application',
      title: 'Checking & Verifying Your Details',
      desc: 'Please wait a moment while we check your application ID and verify your submitted details.',
      progressLabel: 'Checking Progress',
      startPct: 68,
      showSteps: true,
      steps: [
        'Checking your application ID',
        'Verifying your details',
        'Loading application status',
      ],
    },
    certificate: {
      headerIcon: 'workspace_premium',
      headerLabel: 'Certificate Verification',
      centerIcon: 'verified',
      badge: 'Verifying Certificate',
      title: 'Verifying Your Certificate...',
      desc: 'Please wait a moment while we check the certificate number and confirm its authenticity.',
      progressLabel: 'Checking Certificate',
      startPct: 72,
      showSteps: true,
      steps: [
        'Checking certificate ID',
        'Verifying certificate details',
        'Loading verification result',
      ],
    },
    common: {
      headerIcon: 'hourglass_top',
      headerLabel: 'Please Wait',
      centerIcon: 'sync',
      badge: 'Processing',
      title: 'Please Wait...',
      desc: 'We are processing your request. This will only take a moment.',
      progressLabel: 'Loading',
      startPct: 65,
      showSteps: false,
      steps: [],
    },
  };

  let progressTimer = null;
  let safetyTimer = null;
  let progressVal = 65;
  let lastFocusedEl = null;
  let cancelHandler = null;

  function els() {
    return {
      overlay: document.getElementById('upayLoadingOverlay'),
      headerIcon: document.getElementById('upayLoadingHeaderIcon'),
      headerLabel: document.getElementById('upayLoadingHeaderLabel'),
      centerIcon: document.getElementById('upayLoadingCenterIcon'),
      badgeText: document.getElementById('upayLoadingBadgeText'),
      title: document.getElementById('upayLoadingTitle'),
      desc: document.getElementById('upayLoadingDesc'),
      progressLabel: document.getElementById('upayLoadingProgressLabel'),
      percent: document.getElementById('upayLoadingPercent'),
      bar: document.getElementById('upayLoadingBar'),
      stepsWrap: document.getElementById('upayLoadingSteps'),
      step1: document.getElementById('upayStep1Text'),
      step2: document.getElementById('upayStep2Text'),
      step3: document.getElementById('upayStep3Text'),
      refText: document.getElementById('upayLoadingRefText'),
      cancelBtn: document.getElementById('upayLoadingCancelBtn'),
    };
  }

  function updateProgress(pct) {
    const { percent, bar } = els();
    const clamped = Math.max(0, Math.min(100, Math.round(pct)));
    if (percent) percent.textContent = `${clamped}%`;
    if (bar) bar.style.transform = `scaleX(${clamped / 100})`;
  }

  function hide() {
    if (progressTimer) {
      clearInterval(progressTimer);
      progressTimer = null;
    }
    if (safetyTimer) {
      clearTimeout(safetyTimer);
      safetyTimer = null;
    }
    cancelHandler = null;
    const { overlay, cancelBtn } = els();
    if (!overlay) return;
    overlay.classList.add('hidden');
    overlay.setAttribute('aria-hidden', 'true');
    overlay.hidden = true;
    document.body.classList.remove('upay-loading-open');
    if (cancelBtn) cancelBtn.classList.add('hidden');

    if (lastFocusedEl && typeof lastFocusedEl.focus === 'function' && document.contains(lastFocusedEl)) {
      try {
        lastFocusedEl.focus();
      } catch (_) {}
    }
    lastFocusedEl = null;
  }

  function show(options = {}) {
    const preset = MODE_PRESETS[options.mode] || MODE_PRESETS.common;
    const node = els();
    if (!node.overlay) return;

    if (progressTimer) clearInterval(progressTimer);
    if (safetyTimer) clearTimeout(safetyTimer);

    lastFocusedEl = document.activeElement;
    cancelHandler = typeof options.onCancel === 'function' ? options.onCancel : null;

    if (node.headerIcon) node.headerIcon.textContent = preset.headerIcon;
    if (node.headerLabel) node.headerLabel.textContent = preset.headerLabel;
    if (node.centerIcon) node.centerIcon.textContent = preset.centerIcon;
    if (node.badgeText) node.badgeText.textContent = preset.badge;
    if (node.title) node.title.textContent = options.title || preset.title;
    if (node.desc) node.desc.textContent = options.desc || preset.desc;
    if (node.progressLabel) node.progressLabel.textContent = preset.progressLabel;

    if (node.stepsWrap) {
      node.stepsWrap.classList.toggle('hidden', !preset.showSteps);
      if (preset.showSteps && preset.steps.length === 3) {
        if (node.step1) node.step1.textContent = preset.steps[0];
        if (node.step2) node.step2.textContent = preset.steps[1];
        if (node.step3) node.step3.textContent = preset.steps[2];
      }
    }

    if (node.refText) {
      node.refText.textContent = options.refText || (options.mode === 'common' ? 'Processing request' : 'Checking record');
    }

    if (node.cancelBtn) {
      node.cancelBtn.classList.toggle('hidden', !cancelHandler);
    }

    progressVal = preset.startPct;
    updateProgress(progressVal);

    node.overlay.hidden = false;
    node.overlay.classList.remove('hidden');
    node.overlay.setAttribute('aria-hidden', 'false');
    document.body.classList.add('upay-loading-open');
    try {
      node.overlay.focus();
    } catch (_) {}

    progressTimer = setInterval(() => {
      if (progressVal < 96) {
        progressVal += 2;
        updateProgress(progressVal);
      }
    }, 850);

    const maxWaitMs = Number(options.timeoutMs) || 25000;
    safetyTimer = setTimeout(() => {
      if (cancelHandler) cancelHandler();
      hide();
    }, maxWaitMs);
  }

  document.addEventListener('DOMContentLoaded', () => {
    const { cancelBtn } = els();
    if (cancelBtn) {
      cancelBtn.addEventListener('click', () => {
        if (cancelHandler) cancelHandler();
        hide();
      });
    }
  });

  document.addEventListener('keydown', (e) => {
    const { overlay } = els();
    if (e.key === 'Escape' && overlay && !overlay.hidden && cancelHandler) {
      cancelHandler();
      hide();
    }
  });

  window.addEventListener('pageshow', hide);
  window.addEventListener('pagehide', hide);

  window.UPAYLoading = { show, hide };
})();
