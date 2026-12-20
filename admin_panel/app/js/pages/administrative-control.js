import { initAdminShell } from "../components/shell.js";
import { api } from "../services/api.js";
import { confirmDialog, escapeHtml, formatDateTime, showToast } from "../components/ui.js";

(async () => {
  const ctx = await initAdminShell({ activePageId: "admin-control", requiredModule: "admin-control" });
  if (!ctx || ctx.denied) return;

  const root = document.getElementById("page-root");
  root.innerHTML = `
    <div class="space-y-space-lg">
      <div class="bg-surface-container-lowest p-space-lg rounded-xl shadow-sm">
        <h1 class="font-headline-lg text-headline-lg font-bold">Administrative Control</h1>
        <p class="text-body-md text-on-surface-variant">Super Admin governance for approval requests, audit logs, tracking lockouts, and read-only external application tracking lookup.</p>
      </div>

      <div class="bg-surface-container-lowest p-4 rounded-xl shadow-sm flex flex-wrap gap-2">
        <button data-ctab="approvals" type="button" class="ctab px-4 py-2 rounded-lg bg-primary text-on-primary font-label-md font-semibold">Approval Requests</button>
        <button data-ctab="audit" type="button" class="ctab px-4 py-2 rounded-lg bg-surface-container text-on-surface font-label-md font-semibold">Activity &amp; Audit Logs</button>
        <button data-ctab="tracking" type="button" class="ctab px-4 py-2 rounded-lg bg-surface-container text-on-surface font-label-md font-semibold">Tracking DB &amp; Lockouts</button>
      </div>

      <section id="ctrl-approvals" class="bg-surface-container-lowest p-space-lg rounded-xl shadow-sm"></section>
      <section id="ctrl-audit" class="hidden bg-surface-container-lowest p-space-lg rounded-xl shadow-sm"></section>
      <section id="ctrl-tracking" class="hidden space-y-space-lg"></section>
    </div>
  `;

  async function loadApprovals() {
    const resp = await api.get("/api/admin/approvals/?page_size=50");
    const rows = resp.results || [];
    const el = document.getElementById("ctrl-approvals");
    el.innerHTML = rows.length
      ? `<div class="overflow-x-auto"><table class="w-full text-left border-collapse text-body-sm">
          <thead><tr class="border-b border-surface-container text-caption uppercase text-on-surface-variant">
            <th class="py-3 px-4">ID</th><th class="py-3 px-4">Requested By</th><th class="py-3 px-4">Action</th><th class="py-3 px-4">Module</th><th class="py-3 px-4">Status</th><th class="py-3 px-4 text-right">Decision</th>
          </tr></thead>
          <tbody class="divide-y divide-surface-container-low">
            ${rows
              .map(
                (r) => `<tr>
                <td class="py-3 px-4 font-mono text-primary font-semibold">${escapeHtml(r.request_code)}</td>
                <td class="py-3 px-4">${escapeHtml(r.requested_by_name)}</td>
                <td class="py-3 px-4">${escapeHtml(r.action_summary)}</td>
                <td class="py-3 px-4">${escapeHtml(r.target_module)}</td>
                <td class="py-3 px-4">${escapeHtml(r.status.toUpperCase())}</td>
                <td class="py-3 px-4 text-right space-x-1">
                  ${ctx.user.role === "super_admin" && r.status === "pending" ? `<button data-app-dec="${r.id}:approve" class="px-2.5 py-1 rounded bg-secondary text-on-secondary text-caption font-semibold">Approve</button><button data-app-dec="${r.id}:reject" class="px-2.5 py-1 rounded bg-error-container text-error text-caption font-semibold">Reject</button>` : escapeHtml(r.reviewed_by_name || (r.status === "pending" ? "Pending Super Admin" : "—"))}
                </td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table></div>`
      : `<p class="text-body-sm text-on-surface-variant">No approval requests recorded.</p>`;

    el.querySelectorAll("[data-app-dec]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const [id, dec] = btn.dataset.appDec.split(":");
        if (!(await confirmDialog({ title: `${dec.toUpperCase()} Request`, message: `Confirm ${dec}?`, confirmLabel: dec.toUpperCase(), danger: dec === "reject" }))) return;
        await api.post(`/api/admin/approvals/${id}/${dec}/`, {});
        showToast(`Request ${dec}d.`);
        loadApprovals();
      });
    });
  }

  async function loadAudit() {
    const resp = await api.get("/api/admin/audit-logs/?page_size=50");
    const rows = resp.results || [];
    const el = document.getElementById("ctrl-audit");
    el.innerHTML = rows.length
      ? `<div class="overflow-x-auto"><table class="w-full text-left border-collapse text-body-sm">
          <thead><tr class="border-b border-surface-container text-caption uppercase text-on-surface-variant">
            <th class="py-3 px-4">Actor</th><th class="py-3 px-4">Action</th><th class="py-3 px-4">Module</th><th class="py-3 px-4">Outcome</th><th class="py-3 px-4">Timestamp</th>
          </tr></thead>
          <tbody class="divide-y divide-surface-container-low">
            ${rows
              .map(
                (l) => `<tr>
                <td class="py-3 px-4 font-medium">${escapeHtml(l.actor_name)} (${escapeHtml(l.actor_role)})</td>
                <td class="py-3 px-4">${escapeHtml(l.action)}</td>
                <td class="py-3 px-4">${escapeHtml(l.target_module)}</td>
                <td class="py-3 px-4">${escapeHtml(l.outcome)}</td>
                <td class="py-3 px-4 text-on-surface-variant">${formatDateTime(l.created_at)}</td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table></div>`
      : `<p class="text-body-sm text-on-surface-variant">No audit logs recorded.</p>`;
  }

  function openTrackingDetailModal(record) {
    const overlay = document.createElement("div");
    overlay.className = "fixed inset-0 z-[80] flex items-center justify-center p-4 modal-backdrop";
    const paymentDoneLabel =
      record.is_payment_done === "1" || record.is_payment_done === 1 || record.is_payment_done === true
        ? "Completed"
        : record.is_payment_done === "0" || record.is_payment_done === 0 || record.is_payment_done === false
          ? "Pending"
          : "Not available";

    const fields = [
      ["Application Number", record.application_number || "Not available"],
      ["Task ID", record.task_id || "Not available"],
      ["Client Name", record.client_name || "Not available"],
      ["Masked Mobile", record.client_mobile || "Not available"],
      ["Service Name", record.service_name || "Not available"],
      ["Sub-Service", record.sub_service_name || "Not available"],
      ["Current Status", record.status || "Not available"],
      ["Payment Mode", record.payment_mode || "Not available"],
      ["Payment Status", paymentDoneLabel],
      ["Created On", record.created_on || "Not available"],
      ["Last Updated", record.updated_on || "Not available"],
      ["Expected Completion", record.expiration_time || "Not available"],
    ];

    overlay.innerHTML = `
      <div class="bg-surface-container-lowest rounded-xl shadow-2xl max-w-2xl w-full max-h-[90vh] flex flex-col overflow-hidden" role="dialog" aria-modal="true" aria-labelledby="trk-detail-title">
        <div class="px-6 py-4 bg-surface-container-low border-b border-surface-container flex items-center justify-between">
          <div>
            <h3 id="trk-detail-title" class="font-headline-sm text-headline-sm font-bold text-on-surface">Application Tracking Details</h3>
            <p class="text-caption text-on-surface-variant font-mono">${escapeHtml(record.application_number || "")}</p>
          </div>
          <button type="button" data-close class="p-1 rounded-lg hover:bg-surface-container text-on-surface-variant" aria-label="Close">
            <span class="material-symbols-outlined">close</span>
          </button>
        </div>
        <div class="p-6 overflow-y-auto grid grid-cols-1 sm:grid-cols-2 gap-4 text-body-sm">
          ${fields
            .map(
              ([label, val]) => `
            <div class="p-3 rounded-lg bg-surface-container-low border border-outline-variant/40">
              <div class="text-caption uppercase text-on-surface-variant font-semibold">${escapeHtml(label)}</div>
              <div class="mt-1 font-medium text-on-surface break-words">${escapeHtml(val)}</div>
            </div>
          `
            )
            .join("")}
        </div>
        <div class="px-6 py-4 bg-surface-container-low border-t border-surface-container flex justify-end">
          <button type="button" data-close class="px-4 py-2 rounded-lg bg-primary text-on-primary font-label-md font-semibold">Close</button>
        </div>
      </div>
    `;
    overlay.querySelectorAll("[data-close]").forEach((btn) => btn.addEventListener("click", () => overlay.remove()));
    overlay.addEventListener("click", (e) => {
      if (e.target === overlay) overlay.remove();
    });
    document.body.appendChild(overlay);
  }

  async function loadTracking(q = "", serviceId = "", page = 1) {
    const el = document.getElementById("ctrl-tracking");
    const params = new URLSearchParams({ q: q || "", limit: "20", page: String(page || 1) });
    if (serviceId) params.set("service_id", serviceId);

    const [lockResp, appResp] = await Promise.all([
      api.get("/api/admin/tracking/lockouts/"),
      api.get(`/api/admin/tracking/applications/?${params.toString()}`).catch((e) => ({ available: false, message: e.message, records: [] })),
    ]);

    const locks = lockResp.active_lockouts || [];
    const apps = appResp.records || [];
    const serviceOptions = appResp.service_options || [];
    const curPage = Number(appResp.page || page || 1);
    const totalPages = Number(appResp.total_pages || 1);
    const totalCount = Number(appResp.total_count ?? apps.length);

    el.innerHTML = `
      <div class="bg-surface-container-lowest p-space-lg rounded-xl shadow-sm space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 class="font-headline-sm text-headline-sm font-bold">External Tracking Applications (Read-Only SELECT)</h2>
            <p class="text-caption text-on-surface-variant">Connected via Django 'tracking' alias (SELECT-only, mobile numbers masked)</p>
          </div>
          <form id="trk-search-form" class="flex flex-wrap gap-2">
            <select id="trk-service" aria-label="Filter by service" class="px-3 py-1.5 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm">
              <option value="">All Services</option>
              ${serviceOptions
                .map((opt) => `<option value="${escapeHtml(opt.id)}" ${opt.id === serviceId ? "selected" : ""}>${escapeHtml(opt.name)}</option>`)
                .join("")}
            </select>
            <input id="trk-q" value="${escapeHtml(q)}" placeholder="Search app no., client, or status..." class="px-3 py-1.5 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm">
            <button type="submit" class="px-3 py-1.5 rounded-lg bg-primary text-on-primary text-label-sm font-semibold">Search</button>
          </form>
        </div>
        ${appResp.available ? `
          <div class="overflow-x-auto"><table class="w-full text-left border-collapse text-body-sm">
            <thead><tr class="border-b border-surface-container text-caption uppercase text-on-surface-variant">
              <th class="py-2 px-3">App No.</th><th class="py-2 px-3">Client</th><th class="py-2 px-3">Service</th><th class="py-2 px-3">Sub-Service</th><th class="py-2 px-3">Mobile</th><th class="py-2 px-3">Status</th><th class="py-2 px-3">Updated</th><th class="py-2 px-3 text-right">Details</th>
            </tr></thead>
            <tbody class="divide-y divide-surface-container-low">
              ${apps.length
                ? apps
                    .map(
                      (a, idx) => `<tr>
                        <td class="py-2 px-3 font-mono">${escapeHtml(a.application_number || "Not available")}</td>
                        <td class="py-2 px-3">${escapeHtml(a.client_name || "Not available")}</td>
                        <td class="py-2 px-3 font-medium" data-service-id="${escapeHtml(a.service_id || "")}">${escapeHtml(a.service_name || "Not available")}</td>
                        <td class="py-2 px-3 text-on-surface-variant" data-sub-service-id="${escapeHtml(a.sub_service_id || "")}">${escapeHtml(a.sub_service_name || "Not available")}</td>
                        <td class="py-2 px-3">${escapeHtml(a.client_mobile || "****")}</td>
                        <td class="py-2 px-3">${escapeHtml(a.status || "—")}</td>
                        <td class="py-2 px-3">${escapeHtml(a.updated_on || "—")}</td>
                        <td class="py-2 px-3 text-right">
                          <button type="button" data-trk-view="${idx}" title="View details" aria-label="View application ${escapeHtml(a.application_number || "")}" class="inline-flex items-center justify-center w-8 h-8 rounded-lg bg-surface-container text-on-surface hover:bg-primary/10 hover:text-primary transition-colors">
                            <span class="material-symbols-outlined text-[18px] align-middle">visibility</span>
                          </button>
                        </td>
                      </tr>`
                    )
                    .join("")
                : `<tr><td colspan="8" class="py-6 text-center text-on-surface-variant">No tracking applications matched your search criteria.</td></tr>`}
            </tbody>
          </table></div>
          <div class="flex flex-wrap items-center justify-between gap-2 pt-2 text-caption text-on-surface-variant">
            <span>Showing ${apps.length} of ${totalCount} record(s) &bull; Page ${curPage} of ${totalPages}</span>
            <div class="flex gap-2">
              <button type="button" id="trk-prev" ${curPage <= 1 ? "disabled" : ""} class="px-3 py-1 rounded bg-surface-container text-on-surface font-semibold disabled:opacity-40">Previous</button>
              <button type="button" id="trk-next" ${curPage >= totalPages ? "disabled" : ""} class="px-3 py-1 rounded bg-surface-container text-on-surface font-semibold disabled:opacity-40">Next</button>
            </div>
          </div>
        ` : `<div class="p-3 rounded-lg bg-tertiary-fixed/50 text-tertiary text-body-sm">${escapeHtml(appResp.message || "External tracking database unavailable.")}</div>`}
      </div>

      <div class="bg-surface-container-lowest p-space-lg rounded-xl shadow-sm space-y-4">
        <h2 class="font-headline-sm text-headline-sm font-bold">Active Tracking Lockouts (${locks.length})</h2>
        ${locks.length ? `
          <div class="space-y-2">${locks.map((lk) => `
            <div class="flex items-center justify-between p-3 rounded-lg bg-surface-container-low text-body-sm">
              <span>Type: <strong>${escapeHtml(lk.identifier_type)}</strong> &bull; Tier ${lk.lockout_tier} &bull; Locked until ${formatDateTime(lk.locked_until)}</span>
              <button data-unlock="${lk.id}" class="px-3 py-1 rounded bg-primary text-on-primary text-caption font-semibold">Reset Lockout</button>
            </div>
          `).join("")}</div>
        ` : `<p class="text-body-sm text-on-surface-variant">No active tracking lockouts.</p>`}
      </div>
    `;

    el.querySelector("#trk-search-form")?.addEventListener("submit", (e) => {
      e.preventDefault();
      loadTracking(el.querySelector("#trk-q").value.trim(), el.querySelector("#trk-service").value, 1);
    });
    el.querySelector("#trk-service")?.addEventListener("change", () => {
      loadTracking(el.querySelector("#trk-q").value.trim(), el.querySelector("#trk-service").value, 1);
    });
    el.querySelector("#trk-prev")?.addEventListener("click", () => {
      if (curPage > 1) loadTracking(q, serviceId, curPage - 1);
    });
    el.querySelector("#trk-next")?.addEventListener("click", () => {
      if (curPage < totalPages) loadTracking(q, serviceId, curPage + 1);
    });
    el.querySelectorAll("[data-trk-view]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = Number(btn.dataset.trkView);
        if (apps[idx]) openTrackingDetailModal(apps[idx]);
      });
    });
    el.querySelectorAll("[data-unlock]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        await api.post("/api/admin/tracking/lockouts/", { lockout_id: Number(btn.dataset.unlock) });
        showToast("Lockout cleared.");
        loadTracking(q, serviceId, curPage);
      });
    });
  }

  const tabs = {
    approvals: document.getElementById("ctrl-approvals"),
    audit: document.getElementById("ctrl-audit"),
    tracking: document.getElementById("ctrl-tracking"),
  };
  document.querySelectorAll(".ctab").forEach((btn) => {
    btn.addEventListener("click", () => {
      const t = btn.dataset.ctab;
      Object.entries(tabs).forEach(([k, el]) => el.classList.toggle("hidden", k !== t));
      document.querySelectorAll(".ctab").forEach((b) => {
        b.className = b === btn
          ? "ctab px-4 py-2 rounded-lg bg-primary text-on-primary font-label-md font-semibold"
          : "ctab px-4 py-2 rounded-lg bg-surface-container text-on-surface font-label-md font-semibold";
      });
      if (t === "approvals") loadApprovals();
      if (t === "audit") loadAudit();
      if (t === "tracking") loadTracking();
    });
  });

  await loadApprovals();
})();
