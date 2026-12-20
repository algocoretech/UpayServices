import { canAccessModule, initAdminShell } from "../components/shell.js";
import { mountCrudModule } from "../components/crud.js";
import { getApiBaseUrl } from "../services/api.js";
import { escapeHtml, formatDate, formatDateTime } from "../components/ui.js";

(async () => {
  const ctx = await initAdminShell({ activePageId: "customers", requiredModule: "customers" });
  if (!ctx || ctx.denied) return;

  const canExport = canAccessModule(ctx.user, "customers", "export");
  const exportUrl = `${getApiBaseUrl()}/api/admin/inquiries/export/`;

  mountCrudModule({
    container: document.getElementById("page-root"),
    user: ctx.user,
    moduleKey: "customers",
    title: "Customer & Inquiry Management",
    subtitle: "Track citizen inquiries, follow-up dates, staff assignments, and resolution status.",
    endpoint: "/api/admin/inquiries/",
    extraToolbarHtml: canExport
      ? `<a href="${escapeHtml(exportUrl)}" target="_blank" class="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-secondary text-on-secondary font-label-md font-semibold hover:bg-secondary/90 shadow-sm"><span class="material-symbols-outlined text-lg">download</span><span>Export CSV</span></a>`
      : "",
    filters: [
      {
        key: "status",
        options: [
          { value: "all", label: "All Statuses" },
          { value: "new", label: "New" },
          { value: "in_review", label: "In Review" },
          { value: "resolved", label: "Resolved" },
        ],
      },
      {
        key: "followup",
        options: [
          { value: "all", label: "All Follow-ups" },
          { value: "today", label: "Today's Follow-ups" },
          { value: "upcoming", label: "Upcoming Follow-ups" },
        ],
      },
    ],
    columns: [
      { label: "Inquiry ID", render: (r) => `<span class="font-mono font-semibold text-primary">${escapeHtml(r.reference_id)}</span>` },
      {
        label: "Customer",
        render: (r) => `<div><div class="font-semibold">${escapeHtml(r.full_name)}</div><div class="text-caption text-on-surface-variant">${escapeHtml(r.mobile_number)}</div></div>`,
      },
      { label: "Service", render: (r) => escapeHtml(r.service_name_snapshot || r.category_name || "General") },
      { label: "Source", key: "source" },
      { label: "Assigned Staff", key: "assigned_staff_name" },
      { label: "Follow-up", render: (r) => formatDate(r.follow_up_date) },
      { label: "Created", render: (r) => formatDateTime(r.created_at) },
      {
        label: "Status",
        render: (r) => {
          const map = {
            new: "bg-primary-fixed text-primary",
            in_review: "bg-tertiary-fixed text-on-tertiary-fixed-variant",
            resolved: "bg-secondary-fixed text-on-secondary-fixed",
          };
          return `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${map[r.status] || "bg-surface-container"}">${escapeHtml((r.status || "").replace("_", " ").toUpperCase())}</span>`;
        },
      },
    ],
    fields: (existing) => [
      ...(existing ? [{ key: "reference_id", label: "Reference ID", readOnly: true }] : []),
      { key: "full_name", label: "Customer Full Name", required: true },
      { key: "mobile_number", label: "10-Digit Mobile Number", required: true },
      { key: "email", label: "Email Address", type: "email" },
      { key: "service_name_snapshot", label: "Requested Service" },
      { key: "source", label: "Source", default: "admin_entry" },
      { key: "assigned_staff_name", label: "Assigned Staff Name" },
      { key: "follow_up_date", label: "Follow-up Date", type: "date" },
      {
        key: "status",
        label: "Status",
        type: "select",
        default: "new",
        options: [
          { value: "new", label: "New" },
          { value: "in_review", label: "In Review" },
          { value: "resolved", label: "Resolved" },
        ],
      },
      { key: "message", label: "Customer Inquiry Message", type: "textarea", required: true },
      { key: "internal_notes", label: "Internal Follow-up Notes", type: "textarea" },
    ],
  });
})();
