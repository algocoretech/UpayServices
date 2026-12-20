(function () {
  const STORAGE_KEY = 'upay_theme';

  function getPreferredTheme() {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved === 'light' || saved === 'dark') {
      return saved;
    }
    if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
      return 'dark';
    }
    return 'light';
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem(STORAGE_KEY, theme);

    // Switch official SVG logos without CSS filters
    document.querySelectorAll('[data-theme-logo]').forEach((img) => {
      const targetSrc = theme === 'dark' ? img.dataset.darkSrc : img.dataset.lightSrc;
      if (targetSrc) {
        img.src = targetSrc;
      }
    });

    // Switch favicon set
    document.querySelectorAll('[data-theme-favicon]').forEach((link) => {
      const targetHref = theme === 'dark' ? link.dataset.darkHref : link.dataset.lightHref;
      if (targetHref) {
        link.href = targetHref;
      }
    });

    const toggleIcon = document.getElementById('themeToggleIcon');
    if (toggleIcon) {
      toggleIcon.textContent = theme === 'dark' ? 'dark_mode' : 'light_mode';
    }
  }

  // Apply immediately
  applyTheme(getPreferredTheme());

  document.addEventListener('DOMContentLoaded', () => {
    applyTheme(getPreferredTheme());
    const btn = document.getElementById('themeToggleBtn');
    if (btn) {
      btn.addEventListener('click', () => {
        const current = document.documentElement.getAttribute('data-theme') || 'light';
        applyTheme(current === 'dark' ? 'light' : 'dark');
      });
    }
  });
})();
