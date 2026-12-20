// Centralized public runtime configuration reader
export function getRuntimeConfig() {
  const cfg = window.__UPAY_ADMIN_CONFIG__;
  if (!cfg || !cfg.apiBaseUrl || !cfg.firebaseConfig || !cfg.firebaseConfig.apiKey) {
    console.error("Missing runtime-config.js. Run: python3 admin_panel/scripts/build_config.py");
    return {
      apiBaseUrl: "",
      publicWebsiteUrl: "",
      firebaseConfig: null,
    };
  }
  return cfg;
}
