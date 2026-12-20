import { initAdminShell } from "../components/shell.js";
import { mountCrudModule } from "../components/crud.js";
import { escapeHtml, formatDate } from "../components/ui.js";

(async () => {
  const ctx = await initAdminShell({ activePageId: "announcements", requiredModule: "announcements" });
  if (!ctx || ctx.denied) return;

  mountCrudModule({
    container: document.getElementById("page-root"),
    user: ctx.user,
    moduleKey: "announcements",
    title: "Home Page Notice & Announcement Management",
    subtitle: "Manage public circulars, status labels, display position, and expiry windows.",
    endpoint: "/api/admin/notices/",
    columns: [
      { label: "Order", key: "display_order" },
      { label: "Label", key: "label" },
      { label: "Title", key: "title" },
      { label: "Publish Date", render: (r) => formatDate(r.publish_date) },
      { label: "Position", key: "display_position" },
      {
        label: "Status",
        render: (r) =>
          `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${r.is_active ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-error-container text-error"}">${r.is_active ? "Active" : "Hidden"}</span>`,
      },
    ],
    fields: [
      { key: "label", label: "Badge Label", default: "Update", required: true },
      { key: "title", label: "Notice Title", required: true },
      { key: "summary", label: "Short Description / Summary", type: "textarea", required: true },
      { key: "status_label", label: "Status Label (optional)" },
      { key: "cta_label", label: "CTA Label (optional)" },
      { key: "cta_url", label: "CTA URL (optional)" },
      { key: "publish_date", label: "Publish Date", type: "date" },
      { key: "expires_at", label: "Expires At (optional)", type: "datetime-local" },
      {
        key: "display_position",
        label: "Display Position",
        type: "select",
        default: "slider",
        options: [
          { value: "slider", label: "Slider" },
          { value: "scrolling", label: "Scrolling List" },
        ],
      },
      { key: "display_order", label: "Display Order", type: "number", default: 0 },
      { key: "is_active", label: "Active", type: "checkbox", default: true },
    ],
  });
})();
