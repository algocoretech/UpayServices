import { initAdminShell } from "../components/shell.js";
import { mountCrudModule } from "../components/crud.js";
import { resolveMediaUrl } from "../services/api.js";
import { escapeHtml } from "../components/ui.js";

(async () => {
  const ctx = await initAdminShell({ activePageId: "gallery", requiredModule: "gallery" });
  if (!ctx || ctx.denied) return;

  mountCrudModule({
    container: document.getElementById("page-root"),
    user: ctx.user,
    moduleKey: "gallery",
    title: "Gallery Management",
    subtitle: "Upload and organize operations photos displayed in the About Us gallery.",
    endpoint: "/api/admin/gallery/",
    uploadFolder: "gallery",
    columns: [
      { label: "Order", key: "display_order" },
      {
        label: "Preview",
        render: (r) =>
          r.resolved_image_url
            ? `<img src="${escapeHtml(resolveMediaUrl(r.resolved_image_url))}" class="w-16 h-11 object-cover rounded border border-outline-variant/40" alt="">`
            : "—",
      },
      { label: "Title", key: "title" },
      { label: "Album / Category", key: "category" },
      {
        label: "Status",
        render: (r) =>
          `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${r.is_active ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-error-container text-error"}">${r.is_active ? "Active" : "Hidden"}</span>`,
      },
    ],
    fields: [
      { key: "title", label: "Image Title", required: true },
      { key: "category", label: "Album / Category" },
      { key: "caption", label: "Caption" },
      { key: "image_url", label: "Gallery Image", type: "upload", required: true },
      { key: "display_order", label: "Display Order", type: "number", default: 0 },
      { key: "is_active", label: "Active", type: "checkbox", default: true },
    ],
  });
})();
