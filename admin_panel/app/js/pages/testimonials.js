import { initAdminShell } from "../components/shell.js";
import { mountCrudModule } from "../components/crud.js";
import { resolveMediaUrl } from "../services/api.js";
import { escapeHtml } from "../components/ui.js";

(async () => {
  const ctx = await initAdminShell({ activePageId: "testimonials", requiredModule: "testimonials" });
  if (!ctx || ctx.denied) return;

  mountCrudModule({
    container: document.getElementById("page-root"),
    user: ctx.user,
    moduleKey: "testimonials",
    title: "Testimonials Management",
    subtitle: "Manage verified customer reviews. Only records with customer consent are shown publicly.",
    endpoint: "/api/admin/testimonials/",
    uploadFolder: "testimonials",
    columns: [
      {
        label: "Customer",
        render: (r) =>
          `<div class="flex items-center gap-2.5">${r.resolved_photo_url ? `<img src="${escapeHtml(resolveMediaUrl(r.resolved_photo_url))}" class="w-9 h-9 rounded-full object-cover" alt="">` : ""}<div><div class="font-semibold">${escapeHtml(r.customer_name)}</div><div class="text-caption text-on-surface-variant">${escapeHtml(r.location)}</div></div></div>`,
      },
      { label: "Service", key: "service_name" },
      { label: "Rating", render: (r) => `${escapeHtml(r.rating)} / 5` },
      {
        label: "Consent",
        render: (r) =>
          `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${r.has_consent ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-tertiary-fixed text-on-tertiary-fixed-variant"}">${r.has_consent ? "Consented" : "No Consent"}</span>`,
      },
      {
        label: "Status",
        render: (r) =>
          `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${r.is_active ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-error-container text-error"}">${r.is_active ? "Active" : "Hidden"}</span>`,
      },
    ],
    fields: [
      { key: "customer_name", label: "Customer Name", required: true },
      { key: "designation", label: "Designation / Business" },
      { key: "service_name", label: "Service Used" },
      { key: "location", label: "City / Location" },
      { key: "customer_photo_url", label: "Customer Photo", type: "upload" },
      { key: "quote", label: "Review Quote", type: "textarea", required: true },
      { key: "rating", label: "Rating (1-5)", type: "number", default: 5 },
      { key: "review_date", label: "Review Date", type: "date" },
      { key: "display_order", label: "Display Order", type: "number", default: 0 },
      { key: "has_consent", label: "Verified Customer Publish Consent", type: "checkbox", default: false },
      { key: "is_active", label: "Active", type: "checkbox", default: true },
    ],
  });
})();
