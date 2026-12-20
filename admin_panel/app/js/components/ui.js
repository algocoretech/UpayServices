export function escapeHtml(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function formatDate(isoStr) {
  if (!isoStr) return "—";
  const d = new Date(isoStr);
  if (Number.isNaN(d.getTime())) return escapeHtml(isoStr);
  return d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}

export function formatDateTime(isoStr) {
  if (!isoStr) return "—";
  const d = new Date(isoStr);
  if (Number.isNaN(d.getTime())) return escapeHtml(isoStr);
  return d.toLocaleString("en-IN", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function debounce(fn, waitMs = 300) {
  let timer = null;
  return (...args) => {
    clearTimeout(timer);
    timer = setTimeout(() => fn(...args), waitMs);
  };
}

export function showToast(message, type = "success") {
  let container = document.getElementById("upay-toast-container");
  if (!container) {
    container = document.createElement("div");
    container.id = "upay-toast-container";
    container.className = "fixed bottom-5 right-5 z-[100] flex flex-col gap-2 max-w-sm w-full pointer-events-none px-4 sm:px-0";
    document.body.appendChild(container);
  }
  const styles = {
    success: "bg-secondary text-on-secondary",
    error: "bg-error text-on-error",
    warning: "bg-tertiary-container text-on-primary",
    info: "bg-primary text-on-primary",
  };
  const icons = {
    success: "check_circle",
    error: "error",
    warning: "warning",
    info: "info",
  };
  const el = document.createElement("div");
  el.className = `toast-enter pointer-events-auto flex items-center gap-3 px-4 py-3 rounded-xl shadow-lg ${styles[type] || styles.info}`;
  el.innerHTML = `
    <span class="material-symbols-outlined text-xl shrink-0">${icons[type] || "info"}</span>
    <span class="text-body-sm font-medium flex-1">${escapeHtml(message)}</span>
    <button type="button" class="opacity-80 hover:opacity-100" aria-label="Dismiss">
      <span class="material-symbols-outlined text-base">close</span>
    </button>
  `;
  el.querySelector("button").addEventListener("click", () => el.remove());
  container.appendChild(el);
  setTimeout(() => el.remove(), 4500);
}

export function confirmDialog({ title, message, confirmLabel = "Confirm", danger = false }) {
  return new Promise((resolve) => {
    const overlay = document.createElement("div");
    overlay.className = "fixed inset-0 z-[90] flex items-center justify-center p-4 modal-backdrop";
    overlay.innerHTML = `
      <div class="bg-surface-container-lowest rounded-xl shadow-2xl max-w-md w-full overflow-hidden border border-outline-variant/40">
        <div class="p-6">
          <div class="flex items-start gap-3">
            <div class="w-10 h-10 rounded-full flex items-center justify-center shrink-0 ${danger ? "bg-error-container text-error" : "bg-primary-fixed text-primary"}">
              <span class="material-symbols-outlined">${danger ? "warning" : "help"}</span>
            </div>
            <div>
              <h3 class="font-headline-sm text-headline-sm font-bold text-on-surface">${escapeHtml(title)}</h3>
              <p class="font-body-sm text-body-sm text-on-surface-variant mt-1">${escapeHtml(message)}</p>
            </div>
          </div>
        </div>
        <div class="px-6 py-3 bg-surface-container-low flex items-center justify-end gap-2">
          <button type="button" data-action="cancel" class="px-4 py-2 rounded-lg bg-surface-container text-on-surface font-label-md text-label-md font-semibold hover:bg-surface-container-high">Cancel</button>
          <button type="button" data-action="ok" class="px-4 py-2 rounded-lg font-label-md text-label-md font-semibold ${danger ? "bg-error text-on-error hover:bg-error/90" : "bg-primary text-on-primary hover:bg-primary-container"}">${escapeHtml(confirmLabel)}</button>
        </div>
      </div>
    `;
    const cleanup = (val) => {
      overlay.remove();
      resolve(val);
    };
    overlay.querySelector('[data-action="cancel"]').addEventListener("click", () => cleanup(false));
    overlay.querySelector('[data-action="ok"]').addEventListener("click", () => cleanup(true));
    overlay.addEventListener("click", (e) => {
      if (e.target === overlay) cleanup(false);
    });
    document.body.appendChild(overlay);
  });
}

export function renderPagination(container, { page, totalPages, totalCount, onPageChange }) {
  if (!container) return;
  if (totalPages <= 1) {
    container.innerHTML = `<span class="text-caption text-on-surface-variant">Showing ${totalCount} record(s)</span>`;
    return;
  }
  const prevDisabled = page <= 1 ? "opacity-40 pointer-events-none" : "";
  const nextDisabled = page >= totalPages ? "opacity-40 pointer-events-none" : "";
  container.innerHTML = `
    <span class="text-caption text-on-surface-variant">Page ${page} of ${totalPages} (${totalCount} total)</span>
    <div class="flex items-center gap-1.5">
      <button type="button" data-page="${page - 1}" class="px-3 py-1.5 rounded-lg bg-surface-container text-on-surface text-label-sm font-semibold hover:bg-surface-container-high ${prevDisabled}">Previous</button>
      <button type="button" data-page="${page + 1}" class="px-3 py-1.5 rounded-lg bg-surface-container text-on-surface text-label-sm font-semibold hover:bg-surface-container-high ${nextDisabled}">Next</button>
    </div>
  `;
  container.querySelectorAll("button[data-page]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = Number(btn.dataset.page);
      if (target >= 1 && target <= totalPages) onPageChange(target);
    });
  });
}

export const MAX_IMAGE_BYTES = 1 * 1024 * 1024;
export const MAX_DOCUMENT_PDF_BYTES = 5 * 1024 * 1024;
export const ALLOWED_IMAGE_ACCEPT = ".png,.jpg,.jpeg,.webp,image/png,image/jpeg,image/webp";
export const ALLOWED_IMAGE_HELPER_TEXT = "Allowed formats: PNG, JPG, JPEG, WebP only (max 1 MB).";
export const ALLOWED_DOCUMENT_ACCEPT = ".pdf,.png,.jpg,.jpeg,.webp,application/pdf,image/png,image/jpeg,image/webp";
export const ALLOWED_DOCUMENT_HELPER_TEXT =
  "Allowed: PDF (max 5 MB) or PNG, JPG, JPEG, WebP images (max 1 MB).";

export function isAllowedImageFile(file) {
  if (!file) return false;
  const nameOk = /\.(png|jpe?g|webp)$/i.test(file.name || "");
  const mime = (file.type || "").toLowerCase();
  const mimeOk = !mime || mime === "image/png" || mime === "image/jpeg" || mime === "image/jpg" || mime === "image/webp";
  return nameOk && mimeOk;
}

export function validateImageUploadFile(file) {
  if (!file) return { ok: false, message: "Please select an image file." };
  if (!isAllowedImageFile(file)) {
    return { ok: false, message: ALLOWED_IMAGE_HELPER_TEXT };
  }
  if (typeof file.size === "number" && file.size > MAX_IMAGE_BYTES) {
    return { ok: false, message: "Image size must be 1 MB or smaller." };
  }
  if (file.size === 0) {
    return { ok: false, message: "Selected image file is empty." };
  }
  return { ok: true, message: "" };
}

export function validateCandidateDocumentFile(file) {
  if (!file) return { ok: false, message: "Please select a document file." };
  const name = file.name || "";
  const mime = (file.type || "").toLowerCase();
  const isPdf = /\.pdf$/i.test(name) && (!mime || mime === "application/pdf");
  if (isPdf) {
    if (file.size === 0) return { ok: false, message: "Selected PDF file is empty." };
    if (typeof file.size === "number" && file.size > MAX_DOCUMENT_PDF_BYTES) {
      return { ok: false, message: "PDF document size must be 5 MB or smaller." };
    }
    return { ok: true, message: "", format: "pdf" };
  }
  if (isAllowedImageFile(file)) {
    if (file.size === 0) return { ok: false, message: "Selected image file is empty." };
    if (typeof file.size === "number" && file.size > MAX_IMAGE_BYTES) {
      return { ok: false, message: "Image document size must be 1 MB or smaller." };
    }
    return { ok: true, message: "", format: "image" };
  }
  return { ok: false, message: ALLOWED_DOCUMENT_HELPER_TEXT };
}
