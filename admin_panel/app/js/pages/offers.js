import { initAdminShell } from "../components/shell.js";
import { mountCrudModule } from "../components/crud.js";
import { resolveMediaUrl } from "../services/api.js";
import { escapeHtml } from "../components/ui.js";

(async () => {
  const ctx = await initAdminShell({ activePageId: "offers", requiredModule: "offers" });
  if (!ctx || ctx.denied) return;

  mountCrudModule({
    container: document.getElementById("page-root"),
    user: ctx.user,
    moduleKey: "offers",
    title: "Offers & Promotions Management",
    subtitle: "Manage promotional campaigns, promo codes, validity terms, and banner images.",
    endpoint: "/api/admin/offers/",
    uploadFolder: "offers",
    columns: [
      { label: "Order", key: "display_order" },
      {
        label: "Banner",
        render: (r) =>
          r.banner_image_url
            ? `<img src="${escapeHtml(resolveMediaUrl(r.banner_image_url))}" class="w-16 h-10 object-cover rounded" alt="">`
            : "—",
      },
      { label: "Title", key: "title" },
      { label: "Promo Code", key: "promo_code" },
      { label: "Discount", key: "discount_label" },
      {
        label: "Status",
        render: (r) =>
          `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${r.is_active ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-error-container text-error"}">${r.is_active ? "Active" : "Hidden"}</span>`,
      },
    ],
    fields: [
      { key: "label", label: "Offer Label", default: "Special Offer", required: true },
      { key: "title", label: "Offer Title", required: true },
      { key: "description", label: "Description", type: "textarea", required: true },
      { key: "discount_label", label: "Discount / Value Label (e.g. 20% Off)" },
      { key: "promo_code", label: "Promo Code" },
      { key: "validity_text", label: "Validity Text" },
      { key: "terms", label: "Terms & Conditions", type: "textarea" },
      { key: "cta_label", label: "CTA Label", default: "Enquire Now" },
      { key: "cta_url", label: "CTA URL", default: "/contact/" },
      { key: "start_date", label: "Start Date", type: "date" },
      { key: "expires_at", label: "Expires At", type: "datetime-local" },
      { key: "display_order", label: "Display Order", type: "number", default: 0 },
      { key: "is_active", label: "Active", type: "checkbox", default: true },
    ],
  });
})();
