import { canAccessModule, initAdminShell } from "../components/shell.js";
import { api } from "../services/api.js";
import { escapeHtml, formatDateTime, showToast, confirmDialog } from "../components/ui.js";

let currentTimeframe = "30d";
let currentUser = null;

function statusBadge(status) {
  const map = {
    new: "bg-primary-fixed text-primary",
    in_review: "bg-tertiary-fixed text-on-tertiary-fixed-variant",
    resolved: "bg-secondary-fixed text-on-secondary-fixed",
  };
  return `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${map[status] || "bg-surface-container text-on-surface-variant"}">${escapeHtml((status || "").replace("_", " ").toUpperCase())}</span>`;
}

async function loadDashboard() {
  const data = await api.get(`/api/admin/dashboard/summary/?timeframe=${encodeURIComponent(currentTimeframe)}`);
  const k = data.kpis || {};

  const cards = [
    { label: "Total Inquiries", value: k.total_inquiries ?? 0, sub: `${k.new_inquiries ?? 0} new`, icon: "group", color: "text-primary bg-primary-fixed" },
    { label: "Resolved Inquiries", value: k.resolved_inquiries ?? 0, sub: `${k.in_review_inquiries ?? 0} in review`, icon: "task_alt", color: "text-secondary bg-secondary-fixed" },
    { label: "Active Services", value: k.active_services ?? 0, sub: `${k.active_categories ?? 0} categories`, icon: "web", color: "text-primary bg-surface-container" },
    { label: "Active Branches", value: k.active_branches ?? 0, sub: `${k.certificates ?? 0} certificates`, icon: "store", color: "text-tertiary bg-tertiary-fixed" },
  ];
  if (canAccessModule(currentUser, "employees", "view")) {
    cards.push({ label: "Active Employees", value: k.employees ?? 0, sub: "Active roster", icon: "badge", color: "text-primary bg-primary-fixed" });
  }
  if (canAccessModule(currentUser, "interns", "view")) {
    cards.push({ label: "Active Interns", value: k.interns ?? 0, sub: "Active cohort", icon: "school", color: "text-primary bg-primary-fixed" });
  }
  if (canAccessModule(currentUser, "admin-control", "view")) {
    cards.push(
      { label: "Pending Approvals", value: k.pending_approvals ?? 0, sub: "Governance queue", icon: "approval", color: "text-error bg-error-container" },
      { label: "Tracking Lookups", value: k.tracking_logs_recent ?? 0, sub: "Selected timeframe", icon: "track_changes", color: "text-primary bg-surface-container" }
    );
  }
  if (canAccessModule(currentUser, "user-roles", "view")) {
    cards.push({ label: "Active Admin Users", value: k.active_users ?? 0, sub: "Authorized accounts", icon: "admin_panel_settings", color: "text-secondary bg-secondary-fixed" });
  }

  document.getElementById("kpi-grid").innerHTML = cards
    .map(
      (c) => `
      <div class="bg-surface-container-lowest p-5 rounded-xl shadow-sm flex items-start justify-between">
        <div>
          <p class="text-caption uppercase tracking-wider text-on-surface-variant font-semibold">${escapeHtml(c.label)}</p>
          <p class="text-headline-lg font-bold text-on-surface mt-1">${escapeHtml(c.value)}</p>
          <p class="text-body-sm text-on-surface-variant mt-1">${escapeHtml(c.sub)}</p>
        </div>
        <div class="w-10 h-10 rounded-lg ${c.color} flex items-center justify-center shrink-0">
          <span class="material-symbols-outlined">${c.icon}</span>
        </div>
      </div>
    `
    )
    .join("");

  // Inquiry bar visualization
  const total = Math.max(1, k.total_inquiries || 0);
  const bars = [
    { label: "New Inquiries", val: k.new_inquiries || 0, bar: "bg-primary" },
    { label: "In Review", val: k.in_review_inquiries || 0, bar: "bg-tertiary-container" },
    { label: "Resolved", val: k.resolved_inquiries || 0, bar: "bg-secondary" },
  ];
  const rate = k.total_inquiries ? Math.round(((k.resolved_inquiries || 0) / k.total_inquiries) * 100) : 0;
  document.getElementById("inquiry-breakdown-subtitle").textContent =
    `${k.total_inquiries || 0} Total • ${k.resolved_inquiries || 0} Resolved (${rate}% resolution rate)`;
  document.getElementById("inquiry-bars").innerHTML = bars
    .map((b) => {
      const pct = Math.round((b.val / total) * 100);
      return `
        <div>
          <div class="flex justify-between text-body-sm font-medium mb-1">
            <span>${escapeHtml(b.label)}</span>
            <span>${b.val} (${pct}%)</span>
          </div>
          <div class="w-full h-3 rounded-full bg-surface-container-low overflow-hidden">
            <div class="h-full ${b.bar} rounded-full transition-all" style="width:${pct}%"></div>
          </div>
        </div>
      `;
    })
    .join("");

  // Category breakdown
  const cats = data.category_breakdown || [];
  document.getElementById("category-breakdown-list").innerHTML = cats.length
    ? cats
        .map(
          (c) => `
          <div class="flex items-center justify-between p-3 rounded-lg bg-surface-container-low">
            <span class="font-medium text-body-sm text-on-surface">${escapeHtml(c.category)}</span>
            <span class="px-2.5 py-0.5 rounded-full bg-primary-fixed text-primary text-label-sm font-semibold">${c.count}</span>
          </div>
        `
        )
        .join("")
    : `<p class="text-body-sm text-on-surface-variant">No category inquiries recorded in this timeframe.</p>`;

  // Recent inquiries
  const inqs = data.recent_inquiries || [];
  document.getElementById("recent-inquiries-tbody").innerHTML = inqs.length
    ? inqs
        .map(
          (i) => `
          <tr>
            <td class="py-3 px-4 font-mono text-primary font-semibold">${escapeHtml(i.reference_id)}</td>
            <td class="py-3 px-4 font-medium">${escapeHtml(i.full_name)}</td>
            <td class="py-3 px-4">${escapeHtml(i.mobile_number)}</td>
            <td class="py-3 px-4">${escapeHtml(i.service_name_snapshot || i.category_name || "General")}</td>
            <td class="py-3 px-4 text-on-surface-variant">${formatDateTime(i.created_at)}</td>
            <td class="py-3 px-4">${statusBadge(i.status)}</td>
          </tr>
        `
        )
        .join("")
    : `<tr><td colspan="6" class="py-6 text-center text-on-surface-variant">No inquiries yet.</td></tr>`;

  // Governance tables (shown when user has access to admin-control)
  if (canAccessModule(currentUser, "admin-control", "view")) {
    document.getElementById("approvals-section").classList.remove("hidden");
    document.getElementById("audit-section").classList.remove("hidden");

    const isSuperAdmin = currentUser?.role === "super_admin";
    const approvals = data.pending_approvals || [];
    document.getElementById("approvals-tbody").innerHTML = approvals.length
      ? approvals
          .map(
            (r) => `
            <tr>
              <td class="py-3 px-4 font-mono font-semibold text-primary">${escapeHtml(r.request_code)}</td>
              <td class="py-3 px-4">${escapeHtml(r.requested_by_name)} (${escapeHtml(r.requested_by_role)})</td>
              <td class="py-3 px-4">${escapeHtml(r.action_summary)}</td>
              <td class="py-3 px-4">${escapeHtml(r.target_module)}</td>
              <td class="py-3 px-4 text-right space-x-2">
                ${isSuperAdmin ? `<button data-approve="${r.id}" class="px-3 py-1 rounded bg-secondary text-on-secondary text-label-sm font-semibold">Approve</button><button data-reject="${r.id}" class="px-3 py-1 rounded bg-error-container text-error text-label-sm font-semibold">Reject</button>` : `<span class="text-caption text-on-surface-variant">Super Admin Only</span>`}
              </td>
            </tr>
          `
          )
          .join("")
      : `<tr><td colspan="5" class="py-6 text-center text-on-surface-variant">No pending approval requests.</td></tr>`;

    document.querySelectorAll("[data-approve]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!(await confirmDialog({ title: "Approve Request", message: "Execute this pending action?", confirmLabel: "Approve" }))) return;
        await api.post(`/api/admin/approvals/${btn.dataset.approve}/approve/`, {});
        showToast("Request approved and executed.");
        loadDashboard();
      });
    });

    document.querySelectorAll("[data-reject]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!(await confirmDialog({ title: "Reject Request", message: "Reject this request?", confirmLabel: "Reject", danger: true }))) return;
        await api.post(`/api/admin/approvals/${btn.dataset.reject}/reject/`, {});
        showToast("Request rejected.", "info");
        loadDashboard();
      });
    });

    const logs = data.recent_audit_logs || [];
    document.getElementById("audit-tbody").innerHTML = logs.length
      ? logs
          .map(
            (l) => `
            <tr>
              <td class="py-3 px-4 font-medium">${escapeHtml(l.actor_name)}</td>
              <td class="py-3 px-4">${escapeHtml(l.action)}</td>
              <td class="py-3 px-4">${escapeHtml(l.target_module)}</td>
              <td class="py-3 px-4 text-on-surface-variant">${formatDateTime(l.created_at)}</td>
              <td class="py-3 px-4"><span class="px-2 py-0.5 rounded text-caption font-semibold bg-surface-container">${escapeHtml(l.outcome)}</span></td>
            </tr>
          `
          )
          .join("")
      : `<tr><td colspan="5" class="py-6 text-center text-on-surface-variant">No audit logs recorded yet.</td></tr>`;
  }
}

(async () => {
  const ctx = await initAdminShell({ activePageId: "dashboard", requiredModule: "dashboard" });
  if (!ctx || ctx.denied) return;
  currentUser = ctx.user;
  document.getElementById("dashboard-heading").textContent =
    currentUser.role === "super_admin" ? "Super Admin Dashboard" : "Operations Dashboard";

  document.querySelectorAll(".timeframe-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      currentTimeframe = btn.dataset.tf;
      document.querySelectorAll(".timeframe-btn").forEach((b) => {
        b.classList.remove("bg-primary", "text-on-primary", "font-semibold", "shadow-sm");
        b.classList.add("text-on-surface-variant");
      });
      btn.classList.add("bg-primary", "text-on-primary", "font-semibold", "shadow-sm");
      btn.classList.remove("text-on-surface-variant");
      loadDashboard();
    });
  });

  document.getElementById("refresh-dashboard-btn")?.addEventListener("click", loadDashboard);
  await loadDashboard();
})();
