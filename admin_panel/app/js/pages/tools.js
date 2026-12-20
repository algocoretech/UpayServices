import { initAdminShell, canAccessModule } from "../components/shell.js";
import { api } from "../services/api.js";
import { confirmDialog, debounce, escapeHtml, formatDateTime, renderPagination, showToast } from "../components/ui.js";

function formatBytes(bytes) {
  const n = Number(bytes || 0);
  if (n >= 1024 * 1024) return `${(n / (1024 * 1024)).toFixed(2)} MB`;
  if (n >= 1024) return `${Math.round(n / 1024)} KB`;
  return `${n} B`;
}

function slugifyName(name) {
  return String(name || "")
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9\s_-]+/g, "")
    .replace(/[\s]+/g, "-")
    .replace(/-+/g, "-")
    .replace(/^-|-$/g, "")
    .slice(0, 100);
}

(async () => {
  const ctx = await initAdminShell({ activePageId: "tools", requiredModule: "tools" });
  if (!ctx || ctx.denied) return;
  const { user } = ctx;

  const canAdd = canAccessModule(user, "tools", "add");
  const canEdit = canAccessModule(user, "tools", "edit");
  const isSuperAdmin = user.role === "super_admin";

  const root = document.getElementById("page-root");
  root.innerHTML = `
    <div class="space-y-space-lg">
      <div class="bg-surface-container-lowest p-space-lg rounded-xl shadow-sm flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 class="font-headline-lg text-headline-lg font-bold text-on-surface">Tools Portal Management</h1>
          <p class="text-body-md text-on-surface-variant">Publish isolated HTML utilities or multi-file ZIP packages for <span class="font-mono text-primary">tools.upayservices.com</span>.</p>
        </div>
        <div class="flex flex-wrap items-center gap-2">
          ${canAdd ? `<button id="addToolBtn" type="button" class="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-primary text-on-primary font-label-md font-semibold hover:bg-primary-container shadow-sm"><span class="material-symbols-outlined text-lg">upload_file</span><span>Publish Tool</span></button>` : ""}
        </div>
      </div>

      <div class="bg-surface-container-lowest p-space-lg rounded-xl shadow-sm space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div class="relative w-full sm:w-80">
            <span class="material-symbols-outlined absolute left-3 top-1/2 -translate-y-1/2 text-outline text-lg">search</span>
            <input id="toolSearch" type="text" placeholder="Search tools by name or slug..." class="w-full pl-9 pr-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm">
          </div>
          <button id="refreshToolsBtn" type="button" class="p-2 rounded-lg bg-surface-container-low hover:bg-surface-container text-on-surface-variant" title="Refresh">
            <span class="material-symbols-outlined text-lg">refresh</span>
          </button>
        </div>

        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse">
            <thead>
              <tr class="border-b border-surface-container text-caption uppercase text-on-surface-variant bg-surface-container-low/50">
                <th class="py-3 px-4 font-semibold">Order</th>
                <th class="py-3 px-4 font-semibold">Tool &amp; Slug</th>
                <th class="py-3 px-4 font-semibold">Package</th>
                <th class="py-3 px-4 font-semibold">Status</th>
                <th class="py-3 px-4 font-semibold">Updated</th>
                <th class="py-3 px-4 font-semibold text-right">Actions</th>
              </tr>
            </thead>
            <tbody id="toolsTbody" class="divide-y divide-surface-container-low text-body-sm"></tbody>
          </table>
        </div>
        <div id="toolsPagination" class="pt-3 flex flex-wrap items-center justify-between gap-3 border-t border-surface-container-low"></div>
      </div>
    </div>
  `;

  let state = { page: 1, q: "", items: [] };
  const tbody = document.getElementById("toolsTbody");
  const pagEl = document.getElementById("toolsPagination");

  async function loadTools() {
    tbody.innerHTML = `<tr><td colspan="6" class="py-8 text-center text-on-surface-variant">Loading tools...</td></tr>`;
    const qs = new URLSearchParams({ page: String(state.page), page_size: "15" });
    if (state.q) qs.set("q", state.q);
    try {
      const resp = await api.get(`/api/admin/tools/?${qs.toString()}`);
      state.items = resp.results || [];
      if (!state.items.length) {
        tbody.innerHTML = `<tr><td colspan="6" class="py-8 text-center text-on-surface-variant">No tools published yet.</td></tr>`;
      } else {
        tbody.innerHTML = state.items
          .map(
            (t) => `
          <tr class="hover:bg-surface-container-low/40 transition-colors">
            <td class="py-3 px-4 font-mono text-caption">${escapeHtml(t.display_order)}</td>
            <td class="py-3 px-4">
              <div class="flex items-center gap-2.5">
                <div class="w-9 h-9 rounded-lg bg-primary-fixed text-primary flex items-center justify-center shrink-0">
                  <span class="material-symbols-outlined text-[18px]">${escapeHtml(t.icon || "build")}</span>
                </div>
                <div class="min-w-0">
                  <div class="font-semibold text-on-surface">${escapeHtml(t.name)}</div>
                  <div class="text-caption font-mono text-primary">${escapeHtml(t.slug)}${t.legacy_route ? ` &bull; ${escapeHtml(t.legacy_route)}` : ""}</div>
                </div>
              </div>
            </td>
            <td class="py-3 px-4 text-caption">
              <span class="font-semibold uppercase">${escapeHtml(t.package_type)}</span> &bull; ${Number(t.file_count || 1)} file(s) &bull; ${escapeHtml(formatBytes(t.package_size_bytes))}
            </td>
            <td class="py-3 px-4">
              <span class="px-2 py-0.5 rounded-full text-caption font-semibold ${t.is_active ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-error-container text-error"}">${t.is_active ? "ACTIVE" : "INACTIVE"}</span>
            </td>
            <td class="py-3 px-4 text-caption text-on-surface-variant">${formatDateTime(t.updated_at)}</td>
            <td class="py-3 px-4 text-right whitespace-nowrap">
              <div class="inline-flex items-center justify-end gap-1.5">
                ${t.is_active && t.open_url ? `<a href="${escapeHtml(t.open_url)}" target="_blank" rel="noopener" title="Open tool page" aria-label="Open tool page" class="inline-flex items-center justify-center w-8 h-8 rounded-lg bg-surface-container text-on-surface hover:bg-primary/10 hover:text-primary transition-colors"><span class="material-symbols-outlined text-[18px]">open_in_new</span></a>` : ""}
                ${canEdit ? `<button type="button" data-tool-edit="${t.id}" title="Edit record" aria-label="Edit record" class="inline-flex items-center justify-center w-8 h-8 rounded-lg bg-surface-container text-primary hover:bg-primary hover:text-on-primary transition-colors"><span class="material-symbols-outlined text-[18px]">edit</span></button>` : ""}
                ${isSuperAdmin ? `<button type="button" data-tool-delete="${t.id}" title="Delete record" aria-label="Delete record" class="inline-flex items-center justify-center w-8 h-8 rounded-lg bg-error-container text-error hover:bg-error hover:text-on-error transition-colors"><span class="material-symbols-outlined text-[18px]">delete</span></button>` : ""}
              </div>
            </td>
          </tr>
        `
          )
          .join("");
      }

      renderPagination(pagEl, {
        page: resp.page || 1,
        totalPages: resp.total_pages || 1,
        totalCount: resp.count ?? state.items.length,
        onPageChange: (p) => {
          state.page = p;
          loadTools();
        },
      });

      tbody.querySelectorAll("[data-tool-edit]").forEach((btn) => {
        btn.addEventListener("click", () => {
          const tool = state.items.find((x) => String(x.id) === btn.dataset.toolEdit);
          if (tool) openToolModal(tool);
        });
      });
      tbody.querySelectorAll("[data-tool-delete]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const tool = state.items.find((x) => String(x.id) === btn.dataset.toolDelete);
          if (!tool) return;
          const ok = await confirmDialog({
            title: `Delete "${tool.name}"`,
            message: "Permanently remove this tool and its stored package files? To temporarily hide it without deleting, use Edit and uncheck Active.",
            confirmLabel: "Delete Tool",
            danger: true,
          });
          if (!ok) return;
          try {
            await api.delete(`/api/admin/tools/${tool.id}/`);
            showToast("Tool deleted.");
            loadTools();
          } catch (err) {
            showToast(err.message, "error");
          }
        });
      });
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="6" class="py-8 text-center text-error">${escapeHtml(err.message)}</td></tr>`;
    }
  }

  function openToolModal(existing = null) {
    const overlay = document.createElement("div");
    overlay.className = "fixed inset-0 z-[80] flex items-center justify-center p-4 modal-backdrop";
    overlay.innerHTML = `
      <div class="bg-surface-container-lowest rounded-xl shadow-2xl max-w-2xl w-full max-h-[90vh] flex flex-col overflow-hidden">
        <div class="px-6 py-4 bg-surface-container-low border-b border-surface-container flex items-center justify-between">
          <div>
            <h3 class="font-headline-sm text-headline-sm font-bold text-on-surface">${existing ? "Edit Tool Package" : "Publish New Tool"}</h3>
            <p class="text-caption text-on-surface-variant">Uploaded HTML/JS executes inside an isolated sandbox without access to cookies or Firebase tokens.</p>
          </div>
          <button type="button" data-close class="p-1 rounded-lg hover:bg-surface-container text-on-surface-variant"><span class="material-symbols-outlined">close</span></button>
        </div>

        <form id="toolForm" class="p-6 space-y-4 overflow-y-auto flex-1">
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label class="block text-label-sm font-semibold mb-1">Tool Name *</label>
              <input name="name" type="text" required value="${escapeHtml(existing?.name || "")}" class="w-full px-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm">
            </div>
            <div>
              <label class="block text-label-sm font-semibold mb-1">Unique Slug *</label>
              <input name="slug" type="text" required pattern="[a-zA-Z0-9_-]+" value="${escapeHtml(existing?.slug || "")}" placeholder="e.g. gst-calculator" class="w-full px-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm font-mono">
            </div>
          </div>

          <div>
            <label class="block text-label-sm font-semibold mb-1">Description</label>
            <textarea name="description" rows="2" class="w-full px-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm">${escapeHtml(existing?.description || "")}</textarea>
          </div>

          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label class="block text-label-sm font-semibold mb-1">Material Icon Name</label>
              <input name="icon" type="text" value="${escapeHtml(existing?.icon || "build")}" placeholder="build, description, calculate..." class="w-full px-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm font-mono">
            </div>
            <div>
              <label class="block text-label-sm font-semibold mb-1">Display Order</label>
              <input name="display_order" type="number" min="1" value="${Number(existing?.display_order || 1)}" class="w-full px-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm">
            </div>
          </div>

          <div class="p-3.5 rounded-xl bg-surface-container-low border border-outline-variant/50 space-y-2">
            <label class="block text-label-sm font-semibold">${existing ? "Replace Tool HTML / ZIP Package (Optional)" : "Upload Tool HTML File or ZIP Package *"}</label>
            ${existing ? `<p class="text-caption text-on-surface-variant">Current entrypoint: <span class="font-mono">${escapeHtml(existing.entrypoint)}</span> (${escapeHtml(existing.package_type.toUpperCase())}, ${Number(existing.file_count || 1)} file(s))</p>` : ""}
            <input name="package" type="file" accept=".html,.htm,.zip,text/html,application/zip" ${existing ? "" : "required"} class="text-body-sm block w-full">
            <p class="text-caption text-on-surface-variant">Accepted: standalone <code>.html/.htm</code> (max 2 MB) or <code>.zip</code> archive preserving relative CSS, JS &amp; image paths (max 10 MB; server scripts &amp; path traversal blocked).</p>
          </div>

          <label class="flex items-center justify-between p-3 rounded-lg bg-surface-container-low border border-outline-variant/50 cursor-pointer">
            <span class="text-label-md font-medium text-on-surface">Active &amp; Visible to Authorized Tools Users</span>
            <input name="is_active" type="checkbox" ${(existing?.is_active ?? true) ? "checked" : ""} class="w-4 h-4 text-primary rounded">
          </label>
        </form>

        <div class="px-6 py-4 bg-surface-container-low border-t border-surface-container flex items-center justify-end gap-2">
          <button type="button" data-close class="px-4 py-2 rounded-lg bg-surface-container text-on-surface font-label-md font-semibold">Cancel</button>
          <button type="button" data-save-tool class="px-5 py-2 rounded-lg bg-primary text-on-primary font-label-md font-semibold hover:bg-primary-container disabled:opacity-50">${existing ? "Save Changes" : "Publish Tool"}</button>
        </div>
      </div>
    `;

    const form = overlay.querySelector("#toolForm");
    const nameEl = form.elements.name;
    const slugEl = form.elements.slug;
    const saveBtn = overlay.querySelector("[data-save-tool]");
    let slugEditedManually = Boolean(existing);

    slugEl.addEventListener("input", () => {
      slugEditedManually = slugEl.value.trim().length > 0;
    });
    nameEl.addEventListener("input", () => {
      if (!slugEditedManually) {
        slugEl.value = slugifyName(nameEl.value);
      }
    });

    overlay.querySelectorAll("[data-close]").forEach((b) => b.addEventListener("click", () => overlay.remove()));
    overlay.addEventListener("click", (e) => {
      if (e.target === overlay) overlay.remove();
    });

    saveBtn.addEventListener("click", async () => {
      if (!form.reportValidity()) return;
      const fd = new FormData();
      fd.append("name", nameEl.value.trim());
      fd.append("slug", slugEl.value.trim().toLowerCase());
      fd.append("description", form.elements.description.value.trim());
      fd.append("icon", form.elements.icon.value.trim() || "build");
      fd.append("display_order", form.elements.display_order.value || "1");
      fd.append("is_active", form.elements.is_active.checked ? "true" : "false");
      const file = form.elements.package.files?.[0];
      if (file) {
        fd.append("package", file);
      }

      saveBtn.disabled = true;
      try {
        if (existing) {
          await api.patch(`/api/admin/tools/${existing.id}/`, fd);
          showToast("Tool updated.");
        } else {
          await api.upload("/api/admin/tools/", fd);
          showToast("Tool published.");
        }
        overlay.remove();
        loadTools();
      } catch (err) {
        showToast(err.message || "Failed to save tool.", "error");
        saveBtn.disabled = false;
      }
    });

    document.body.appendChild(overlay);
  }

  document.getElementById("addToolBtn")?.addEventListener("click", () => openToolModal(null));
  document.getElementById("refreshToolsBtn").addEventListener("click", loadTools);
  document.getElementById("toolSearch").addEventListener(
    "input",
    debounce((e) => {
      state.q = e.target.value.trim();
      state.page = 1;
      loadTools();
    }, 300)
  );

  loadTools();
})();
