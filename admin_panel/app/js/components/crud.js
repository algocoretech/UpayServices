import { api, resolveMediaUrl } from "../services/api.js";
import { canAccessModule } from "./shell.js";
import {
  ALLOWED_IMAGE_ACCEPT,
  ALLOWED_IMAGE_HELPER_TEXT,
  confirmDialog,
  debounce,
  escapeHtml,
  validateImageUploadFile,
  renderPagination,
  showToast,
} from "./ui.js";

/**
 * Reusable Stitch-styled CRUD Resource Controller.
 * Renders search/filter toolbar, data table, pagination, and Add/Edit/View modals.
 */
export function mountCrudModule({
  container,
  user,
  moduleKey,
  title,
  subtitle,
  endpoint,
  uploadFolder = "",
  columns,
  fields,
  filters = [],
  extraToolbarHtml = "",
  hideAddButton = false,
  hideEditAction = false,
  hideViewAction = false,
  useIconActions = true,
  onViewClick = null,
  customRowActions = null,
  formExtension = null,
  onAfterRender = null,
}) {
  let state = { page: 1, q: "", filterValues: {}, items: [] };
  const canAdd = !hideAddButton && canAccessModule(user, moduleKey, "add");
  const canEdit = !hideEditAction && canAccessModule(user, moduleKey, "edit");
  const canDelete = canAccessModule(user, moduleKey, "manage");

  container.innerHTML = `
    <div class="space-y-space-lg">
      <div class="bg-surface-container-lowest p-space-lg rounded-xl shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 class="font-headline-lg text-headline-lg font-bold text-on-surface">${escapeHtml(title)}</h1>
          <p class="text-body-md text-on-surface-variant">${escapeHtml(subtitle)}</p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          ${extraToolbarHtml}
          ${canAdd ? `<button type="button" data-crud-add class="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-primary text-on-primary font-label-md font-semibold hover:bg-primary-container shadow-sm"><span class="material-symbols-outlined text-lg">add</span><span>Add New</span></button>` : ""}
        </div>
      </div>

      <div class="bg-surface-container-lowest p-space-lg rounded-xl shadow-sm space-y-4">
        <div class="flex flex-wrap items-center gap-3 justify-between">
          <div class="relative w-full sm:w-80">
            <span class="material-symbols-outlined absolute left-3 top-1/2 -translate-y-1/2 text-outline text-lg">search</span>
            <input type="text" data-crud-search placeholder="Search records..." class="w-full pl-9 pr-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm focus:outline-none focus:ring-2 focus:ring-primary/20">
          </div>
          <div class="flex flex-wrap items-center gap-2" data-crud-filters>
            ${filters
              .map(
                (f) => `
              <select data-filter-key="${escapeHtml(f.key)}" class="px-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm">
                ${f.options.map((o) => `<option value="${escapeHtml(o.value)}">${escapeHtml(o.label)}</option>`).join("")}
              </select>
            `
              )
              .join("")}
            <button type="button" data-crud-refresh class="p-2 rounded-lg bg-surface-container-low hover:bg-surface-container text-on-surface-variant" title="Refresh">
              <span class="material-symbols-outlined text-lg">refresh</span>
            </button>
          </div>
        </div>

        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse">
            <thead>
              <tr class="border-b border-surface-container text-caption uppercase text-on-surface-variant bg-surface-container-low/50">
                ${columns.map((c) => `<th class="py-3 px-4 font-semibold">${escapeHtml(c.label)}</th>`).join("")}
                <th class="py-3 px-4 font-semibold text-right">Actions</th>
              </tr>
            </thead>
            <tbody data-crud-tbody class="divide-y divide-surface-container-low text-body-sm"></tbody>
          </table>
        </div>

        <div data-crud-pagination class="pt-3 flex flex-wrap items-center justify-between gap-3 border-t border-surface-container-low"></div>
      </div>
    </div>
  `;

  const tbody = container.querySelector("[data-crud-tbody]");
  const pagEl = container.querySelector("[data-crud-pagination]");
  const searchInput = container.querySelector("[data-crud-search]");

  async function load() {
    tbody.innerHTML = `<tr><td colspan="${columns.length + 1}" class="py-8 text-center text-on-surface-variant">Loading records...</td></tr>`;
    const qs = new URLSearchParams({ page: String(state.page), page_size: "15" });
    if (state.q) qs.set("q", state.q);
    for (const [k, v] of Object.entries(state.filterValues)) {
      if (v && v !== "all") qs.set(k, v);
    }
    try {
      const resp = await api.get(`${endpoint}?${qs.toString()}`);
      state.items = resp.results || [];
      if (!state.items.length) {
        tbody.innerHTML = `<tr><td colspan="${columns.length + 1}" class="py-8 text-center text-on-surface-variant">No records found.</td></tr>`;
      } else {
        tbody.innerHTML = state.items
          .map((item) => {
            const extraActions = customRowActions ? customRowActions(item) : "";
            const showViewBtn = !hideViewAction;
            let actionButtons = extraActions;
            if (showViewBtn) {
              actionButtons += `<button type="button" data-view-id="${item.id}" title="View details" aria-label="View details" class="inline-flex items-center justify-center w-8 h-8 rounded-lg bg-surface-container text-on-surface hover:bg-primary/10 hover:text-primary transition-colors"><span class="material-symbols-outlined text-[18px]">visibility</span></button>`;
            }
            if (canEdit) {
              actionButtons += `<button type="button" data-edit-id="${item.id}" title="Edit record" aria-label="Edit record" class="inline-flex items-center justify-center w-8 h-8 rounded-lg bg-surface-container text-primary hover:bg-primary hover:text-on-primary transition-colors"><span class="material-symbols-outlined text-[18px]">edit</span></button>`;
            }
            if (canDelete) {
              actionButtons += `<button type="button" data-delete-id="${item.id}" title="Delete record" aria-label="Delete record" class="inline-flex items-center justify-center w-8 h-8 rounded-lg bg-error-container text-error hover:bg-error hover:text-on-error transition-colors"><span class="material-symbols-outlined text-[18px]">delete</span></button>`;
            }
        return `
          <tr class="hover:bg-surface-container-low/40 transition-colors">
            ${columns.map((c) => `<td class="py-3 px-4 align-middle">${c.render ? c.render(item) : escapeHtml(item[c.key] ?? "—")}</td>`).join("")}
            <td class="py-3 px-4 text-right whitespace-nowrap">
              <div class="inline-flex items-center justify-end gap-1.5">${actionButtons}</div>
            </td>
          </tr>
        `;
          })
          .join("");
      }

      renderPagination(pagEl, {
        page: resp.page || 1,
        totalPages: resp.total_pages || 1,
        totalCount: resp.count ?? state.items.length,
        onPageChange: (p) => {
          state.page = p;
          load();
        },
      });

      tbody.querySelectorAll("[data-edit-id]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const item = state.items.find((x) => String(x.id) === btn.dataset.editId);
          if (item) openFormModal(item, false);
        });
      });
      tbody.querySelectorAll("[data-view-id]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const item = state.items.find((x) => String(x.id) === btn.dataset.viewId);
          if (!item) return;
          if (onViewClick) {
            onViewClick(item, load);
          } else {
            openFormModal(item, true);
          }
        });
      });
      tbody.querySelectorAll("[data-delete-id]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const id = btn.dataset.deleteId;
          const ok = await confirmDialog({
            title: "Delete Record",
            message:
              user.role === "super_admin"
                ? "This will permanently delete the record from MySQL."
                : "Your role requires Super Admin approval for deletions. Submit a deletion approval request?",
            confirmLabel: user.role === "super_admin" ? "Delete" : "Submit Request",
            danger: true,
          });
          if (!ok) return;
          try {
            const delResp = await api.delete(`${endpoint}${id}/`);
            if (delResp.approval_required) {
              showToast(delResp.message || "Submitted for Super Admin approval.", "info");
            } else {
              showToast("Record deleted.");
            }
            load();
          } catch (err) {
            showToast(err.message, "error");
          }
        });
      });

      if (onAfterRender) onAfterRender(state.items, load);
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="${columns.length + 1}" class="py-8 text-center text-error">${escapeHtml(err.message)}</td></tr>`;
    }
  }

  function openFormModal(existing = null, readOnly = false) {
    const overlay = document.createElement("div");
    overlay.className = "fixed inset-0 z-[80] flex items-center justify-center p-4 modal-backdrop";
    const resolvedFields = typeof fields === "function" ? fields(existing) : fields;

    const formRows = resolvedFields
      .map((f) => {
        const val = existing ? existing[f.key] ?? f.default ?? "" : f.default ?? "";
        const dis = readOnly || f.readOnly ? "disabled" : "";
        if (f.type === "checkbox") {
          const checked = val ? "checked" : "";
        return `
            <label class="flex items-center justify-between p-3 rounded-lg bg-surface-container-low border border-outline-variant/50 cursor-pointer">
              <span class="text-label-md font-medium text-on-surface">${escapeHtml(f.label)}</span>
              <input type="checkbox" name="${escapeHtml(f.key)}" ${checked} ${dis} class="w-4 h-4 text-primary rounded">
            </label>
          `;
        }
        if (f.type === "textarea") {
        return `
            <div>
              <label class="block text-label-sm font-semibold mb-1">${escapeHtml(f.label)}</label>
              <textarea name="${escapeHtml(f.key)}" rows="${f.rows || 3}" ${f.required ? "required" : ""} ${dis} class="w-full px-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm">${escapeHtml(val)}</textarea>
            </div>
          `;
        }
        if (f.type === "select") {
          const opts = (f.options || [])
            .map((o) => `<option value="${escapeHtml(o.value)}" ${String(val) === String(o.value) ? "selected" : ""}>${escapeHtml(o.label)}</option>`)
            .join("");
        return `
            <div>
              <label class="block text-label-sm font-semibold mb-1">${escapeHtml(f.label)}</label>
              <select name="${escapeHtml(f.key)}" ${f.required ? "required" : ""} ${dis} class="w-full px-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm">${opts}</select>
            </div>
          `;
        }
        if (f.type === "upload") {
          const resolvedPreview = val ? resolveMediaUrl(val) : "";
        return `
            <div class="p-3 rounded-lg bg-surface-container-low border border-outline-variant/50 space-y-2">
              <label class="block text-label-sm font-semibold">${escapeHtml(f.label)}</label>
              <div class="flex items-center gap-3">
                ${
                  resolvedPreview
                    ? `<img data-upload-preview="${escapeHtml(f.key)}" src="${escapeHtml(resolvedPreview)}" alt="${escapeHtml(f.label)}" class="w-14 h-14 rounded-lg object-cover border border-outline-variant/60 bg-surface-container-lowest shrink-0">`
                    : `<div data-upload-preview-placeholder="${escapeHtml(f.key)}" class="w-14 h-14 rounded-lg bg-surface-container flex items-center justify-center text-on-surface-variant shrink-0"><span class="material-symbols-outlined">person</span></div>`
                }
                <div class="min-w-0 flex-1 space-y-1">
                  ${val ? `<p class="text-caption text-on-surface-variant truncate">Current: <a class="text-primary underline" target="_blank" href="${escapeHtml(resolvedPreview)}">${escapeHtml(val)}</a></p>` : `<p class="text-caption text-on-surface-variant">No photo uploaded yet.</p>`}
                  ${!readOnly ? `<input type="file" data-upload-target="${escapeHtml(f.key)}" accept="${escapeHtml(ALLOWED_IMAGE_ACCEPT)}" class="text-body-sm block w-full">` : ""}
                </div>
              </div>
              ${!readOnly ? `<p class="text-caption text-on-surface-variant">${escapeHtml(ALLOWED_IMAGE_HELPER_TEXT)}</p>` : ""}
              <input type="text" name="${escapeHtml(f.key)}" value="${escapeHtml(val)}" placeholder="${escapeHtml(f.placeholder || "Or paste URL / path")}" ${dis} class="w-full px-3 py-2 rounded-lg bg-surface-container-lowest border border-outline-variant/50 text-body-sm">
            </div>
          `;
        }
        if (f.type === "password") {
          return `
            <div>
              <label class="block text-label-sm font-semibold mb-1">${escapeHtml(f.label)}</label>
              <div class="relative">
                <input type="password" data-password-input name="${escapeHtml(f.key)}" value="" autocomplete="${escapeHtml(f.autoComplete || "new-password")}" ${f.minLength ? `minlength="${Number(f.minLength)}"` : ""} ${f.placeholder ? `placeholder="${escapeHtml(f.placeholder)}"` : ""} ${f.required ? "required" : ""} ${dis} class="w-full px-3 py-2 pr-10 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm">
                <button type="button" data-pwd-toggle="${escapeHtml(f.key)}" aria-label="Show password" title="Show password" class="absolute right-2.5 top-1/2 -translate-y-1/2 text-on-surface-variant hover:text-primary p-1">
                  <span class="material-symbols-outlined text-[18px]">visibility</span>
                </button>
              </div>
            </div>
          `;
        }
        return `
          <div>
            <label class="block text-label-sm font-semibold mb-1">${escapeHtml(f.label)}</label>
            <input type="${escapeHtml(f.type || "text")}" name="${escapeHtml(f.key)}" value="${escapeHtml(val)}" ${f.placeholder ? `placeholder="${escapeHtml(f.placeholder)}"` : ""} ${f.required ? "required" : ""} ${dis} class="w-full px-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm">
          </div>
        `;
      })
      .join("");

    overlay.innerHTML = `
      <div class="bg-surface-container-lowest rounded-xl shadow-2xl max-w-2xl w-full max-h-[90vh] flex flex-col overflow-hidden">
        <div class="px-6 py-4 bg-surface-container-low border-b border-surface-container flex items-center justify-between">
          <h3 data-modal-title class="font-headline-sm text-headline-sm font-bold text-on-surface">
            ${readOnly ? "View" : existing ? "Edit" : "Add"} ${escapeHtml(title)}
          </h3>
          <button type="button" data-close class="p-1 rounded-lg hover:bg-surface-container text-on-surface-variant" aria-label="Close">
            <span class="material-symbols-outlined">close</span>
          </button>
        </div>
        <form data-crud-form class="p-6 space-y-4 overflow-y-auto flex-1">
          ${formRows}
          ${!readOnly && formExtension ? `<div data-form-extension class="pt-2 border-t border-surface-container"></div>` : ""}
        </form>
        <div class="px-6 py-4 bg-surface-container-low border-t border-surface-container flex items-center justify-end gap-2">
          <button type="button" data-close class="px-4 py-2 rounded-lg bg-surface-container text-on-surface font-label-md font-semibold">Close</button>
          ${!readOnly ? `<button type="button" data-save class="px-5 py-2 rounded-lg bg-primary text-on-primary font-label-md font-semibold hover:bg-primary-container disabled:opacity-50">Save Changes</button>` : ""}
        </div>
      </div>
    `;

    let currentExisting = existing;
    let isSubmitting = false;
    const saveBtn = overlay.querySelector("[data-save]");
    const closeBtns = Array.from(overlay.querySelectorAll("[data-close]"));
    const titleEl = overlay.querySelector("[data-modal-title]");
    const form = overlay.querySelector("[data-crud-form]");

    function setBusy(busy, saveLabel = "") {
      isSubmitting = Boolean(busy);
      if (saveBtn) {
        saveBtn.disabled = isSubmitting;
        if (saveLabel) {
          saveBtn.textContent = saveLabel;
        } else if (!isSubmitting) {
          saveBtn.textContent = ext?.hasPendingFailures?.() ? "Retry Failed Uploads" : "Save Changes";
        }
      }
      closeBtns.forEach((b) => {
        b.disabled = isSubmitting;
      });
      ext?.setDisabled?.(isSubmitting);
    }

    function clearPasswordInputs() {
      overlay.querySelectorAll("[data-password-input]").forEach((input) => {
        input.value = "";
        input.setAttribute("type", "password");
        const btn = overlay.querySelector(`[data-pwd-toggle="${input.name}"]`);
        const icon = btn?.querySelector(".material-symbols-outlined");
        if (icon) icon.textContent = "visibility";
        btn?.setAttribute("aria-label", "Show password");
        btn?.setAttribute("title", "Show password");
      });
    }

    overlay.querySelectorAll("[data-pwd-toggle]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const input = overlay.querySelector(`[data-password-input][name="${btn.dataset.pwdToggle}"]`);
        const icon = btn.querySelector(".material-symbols-outlined");
        if (!input || !icon) return;
        const hidden = input.getAttribute("type") === "password";
        input.setAttribute("type", hidden ? "text" : "password");
        icon.textContent = hidden ? "visibility_off" : "visibility";
        btn.setAttribute("aria-label", hidden ? "Hide password" : "Show password");
        btn.setAttribute("title", hidden ? "Hide password" : "Show password");
      });
    });

    const ext =
      !readOnly && formExtension
        ? formExtension({
            overlay,
            form,
            extensionEl: overlay.querySelector("[data-form-extension]"),
            existing: currentExisting,
            user,
            setBusy,
            clearPasswordInputs,
            getIsBusy: () => isSubmitting,
            getOwnerId: () => currentExisting?.id || null,
            reloadTable: load,
          })
        : null;

    closeBtns.forEach((b) =>
      b.addEventListener("click", () => {
        if (!isSubmitting) overlay.remove();
      })
    );
    overlay.addEventListener("click", (e) => {
      if (e.target === overlay && !isSubmitting) overlay.remove();
    });

    overlay.querySelectorAll("[data-upload-target]").forEach((fileInput) => {
      fileInput.addEventListener("change", async () => {
        const file = fileInput.files?.[0];
        if (!file) return;
        const check = validateImageUploadFile(file);
        if (!check.ok) {
          fileInput.value = "";
          showToast(check.message, "error");
          return;
        }
        if (!uploadFolder) {
          showToast("Upload folder is not configured for this module.", "error");
          return;
        }
        const fd = new FormData();
        fd.append("file", file);
        fd.append("folder", uploadFolder);
        try {
          const up = await api.upload("/api/admin/uploads/", fd);
          const targetKey = fileInput.dataset.uploadTarget;
          const targetInput = overlay.querySelector(`[name="${targetKey}"]`);
          if (targetInput) targetInput.value = up.url;
          const resolved = resolveMediaUrl(up.url);
          const imgPrev = overlay.querySelector(`[data-upload-preview="${targetKey}"]`);
          if (imgPrev) {
            imgPrev.src = resolved;
          } else {
            const ph = overlay.querySelector(`[data-upload-preview-placeholder="${targetKey}"]`);
            if (ph) {
              const img = document.createElement("img");
              img.setAttribute("data-upload-preview", targetKey);
              img.src = resolved;
              img.alt = targetKey;
              img.className = "w-14 h-14 rounded-lg object-cover border border-outline-variant/60 bg-surface-container-lowest shrink-0";
              ph.replaceWith(img);
            }
          }
          showToast("File uploaded.");
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });

    saveBtn?.addEventListener("click", async () => {
      if (isSubmitting) return;
      if (!form.reportValidity()) return;
      if (ext?.validateBeforeSave && !ext.validateBeforeSave()) return;

      const payload = {};
      for (const f of resolvedFields) {
        if (f.readOnly) continue;
        const el = form.elements[f.key];
        if (!el) continue;
        if (f.type === "checkbox") {
          payload[f.key] = Boolean(el.checked);
        } else if (f.type === "number") {
          payload[f.key] = el.value === "" ? 0 : Number(el.value);
        } else if (f.type === "date" || f.type === "datetime-local") {
          payload[f.key] = el.value === "" ? null : el.value;
        } else {
          payload[f.key] = el.value;
        }
      }

      if (ext?.mutatePayload) {
        ext.mutatePayload(payload);
      }

      const wasNew = !currentExisting;
      setBusy(true, wasNew ? "Saving record..." : "Updating record...");
      try {
        const savedResp = currentExisting
          ? await api.patch(`${endpoint}${currentExisting.id}/`, payload)
          : await api.post(endpoint, payload);
        clearPasswordInputs();
        if (savedResp?.data) {
          currentExisting = savedResp.data;
          if (titleEl) {
            titleEl.textContent = `Edit ${title}`;
          }
          for (const f of resolvedFields) {
            if (f.readOnly && currentExisting[f.key] !== undefined) {
              const roEl = form.elements[f.key];
              if (roEl) roEl.value = currentExisting[f.key] ?? "";
            }
          }
        }
        load();
      } catch (err) {
        clearPasswordInputs();
        setBusy(false, "Save Changes");
        showToast(err.message, "error");
        return;
      }

      if (ext?.afterCandidateSaved) {
        const outcome = await ext.afterCandidateSaved(currentExisting, { setBusy });
        if (outcome && !outcome.allSucceeded) {
          setBusy(false, "Retry Failed Uploads");
          load();
          return;
        }
      }

      setBusy(false, "Save Changes");
      showToast(wasNew ? "Record created." : "Record updated.");
      overlay.remove();
      load();
    });

    document.body.appendChild(overlay);
  }

  container.querySelector("[data-crud-add]")?.addEventListener("click", () => openFormModal(null, false));
  container.querySelector("[data-crud-refresh]")?.addEventListener("click", load);
  searchInput?.addEventListener(
    "input",
    debounce(() => {
      state.q = searchInput.value.trim();
      state.page = 1;
      load();
    }, 300)
  );
  container.querySelectorAll("[data-filter-key]").forEach((sel) => {
    sel.addEventListener("change", () => {
      state.filterValues[sel.dataset.filterKey] = sel.value;
      state.page = 1;
      load();
    });
  });

  load();
  return { reload: load, openFormModal };
}
