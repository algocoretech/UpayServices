import { initAdminShell } from "../components/shell.js";
import { api, resolveMediaUrl } from "../services/api.js";
import { updateFirebasePassword, firebaseSignOut, mapFirebaseError } from "../services/firebase.js";
import {
  ALLOWED_IMAGE_HELPER_TEXT,
  escapeHtml,
  formatDateTime,
  validateImageUploadFile,
  showToast,
  confirmDialog,
} from "../components/ui.js";

function renderDevices(devices) {
  const wrap = document.getElementById("devices-list");
  if (!devices.length) {
    wrap.innerHTML = `<p class="py-4 text-body-sm text-on-surface-variant">No active trusted devices recorded.</p>`;
    return;
  }
  wrap.innerHTML = devices
    .map(
      (d) => `
      <div class="py-4 flex flex-wrap items-center justify-between gap-4">
        <div class="flex items-center gap-3">
          <div class="w-10 h-10 rounded-lg bg-primary-fixed text-primary flex items-center justify-center">
            <span class="material-symbols-outlined">devices</span>
          </div>
          <div>
            <p class="font-semibold text-body-md text-on-surface">
              ${escapeHtml(d.device_name)}
              ${d.is_current ? '<span class="ml-2 px-2 py-0.5 rounded bg-secondary-fixed text-on-secondary-fixed text-caption font-semibold">Current Browser</span>' : ""}
            </p>
            <p class="text-caption text-on-surface-variant">
              Last used: ${formatDateTime(d.last_used_at)} &bull; Expires: ${formatDateTime(d.expires_at)}
            </p>
          </div>
        </div>
        <button data-revoke-dev="${d.id}" type="button" class="px-3 py-1.5 rounded-lg bg-error-container text-error text-label-sm font-semibold hover:bg-error hover:text-on-error">
          Revoke Device
        </button>
      </div>
    `
    )
    .join("");

  wrap.querySelectorAll("[data-revoke-dev]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const ok = await confirmDialog({
        title: "Revoke Trusted Device",
        message: "This browser will require fresh email verification on next sign-in.",
        confirmLabel: "Revoke",
        danger: true,
      });
      if (!ok) return;
      const resp = await api.post(`/api/admin/auth/devices/${btn.dataset.revokeDev}/revoke/`, {});
      if (resp.revoked_current_device) {
        await firebaseSignOut();
        window.location.href = "login.html";
        return;
      }
      showToast("Trusted device revoked.");
      await loadMe();
    });
  });
}

async function loadMe() {
  const me = await api.get("/api/admin/auth/me/");
  const u = me.user;
  document.getElementById("prof-name").value = u.full_name || "";
  document.getElementById("prof-mobile").value = u.mobile_number || "";
  document.getElementById("prof-email").value = u.email || "";
  document.getElementById("prof-role").value = (u.role || "").replace("_", " ").toUpperCase();
  document.getElementById("profile-photo-url").value = u.photo_url || "";
  if (u.photo_url) {
    document.getElementById("profile-photo-preview").src = resolveMediaUrl(u.photo_url);
  }
  renderDevices(me.trusted_devices || []);
}

(async () => {
  const ctx = await initAdminShell({ activePageId: "profile" });
  if (!ctx || ctx.denied) return;
  await loadMe();

  document.getElementById("profile-photo-file").addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const check = validateImageUploadFile(file);
    if (!check.ok) {
      e.target.value = "";
      showToast(check.message, "error");
      return;
    }
    const fd = new FormData();
    fd.append("file", file);
    fd.append("folder", "profile");
    try {
      const up = await api.upload("/api/admin/uploads/", fd);
      document.getElementById("profile-photo-url").value = up.url;
      document.getElementById("profile-photo-preview").src = resolveMediaUrl(up.url);
      showToast("Photo uploaded. Click Save Profile to apply.");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("profile-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await api.patch("/api/admin/auth/me/", {
        full_name: document.getElementById("prof-name").value.trim(),
        mobile_number: document.getElementById("prof-mobile").value.trim(),
        photo_url: document.getElementById("profile-photo-url").value.trim(),
      });
      showToast("Profile updated.");
      await loadMe();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("password-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const cur = document.getElementById("cur-pwd").value;
    const nw = document.getElementById("new-pwd").value;
    const cnf = document.getElementById("cnf-pwd").value;
    if (nw !== cnf) {
      showToast("New passwords do not match.", "error");
      return;
    }
    try {
      const email = document.getElementById("prof-email").value.trim();
      const idToken = await updateFirebasePassword(cur, nw, email);
      await api.post(
        "/api/admin/auth/password-reset-ack/",
        { id_token: idToken },
        { headers: { Authorization: `Bearer ${idToken}` } }
      );
      showToast("Password updated. Please sign in again on your devices.");
      await firebaseSignOut();
      window.location.href = "login.html";
    } catch (err) {
      showToast(mapFirebaseError(err), "error");
    }
  });

  document.getElementById("untrust-logout-btn").addEventListener("click", async () => {
    await api.post("/api/admin/auth/logout/", { revoke_device: true }, { skipAuthRedirect: true });
    await firebaseSignOut();
    window.location.href = "login.html";
  });
})();
