import { initAdminShell } from "../components/shell.js";
import { mountCrudModule } from "../components/crud.js";
import { resolveMediaUrl } from "../services/api.js";
import { escapeHtml } from "../components/ui.js";

(async () => {
  const ctx = await initAdminShell({ activePageId: "hero-faq", requiredModule: "hero-faq" });
  if (!ctx || ctx.denied) return;
  const { user } = ctx;

  const heroRoot = document.getElementById("hero-root");
  const faqRoot = document.getElementById("faq-root");

  mountCrudModule({
    container: heroRoot,
    user,
    moduleKey: "hero-faq",
    title: "Homepage Hero Banners",
    subtitle: "Manage active hero slider banners (max 5 rendered on the Public Homepage).",
    endpoint: "/api/admin/hero-slides/",
    uploadFolder: "hero",
    columns: [
      { label: "Order", key: "display_order" },
      {
        label: "Banner",
        render: (r) =>
          r.resolved_image_url
            ? `<img src="${escapeHtml(resolveMediaUrl(r.resolved_image_url))}" class="w-20 h-11 object-cover rounded border border-outline-variant/40" alt="">`
            : `<span class="text-caption text-on-surface-variant">No image</span>`,
      },
      { label: "Heading", key: "title" },
      {
        label: "Status",
        render: (r) =>
          `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${r.is_active ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-error-container text-error"}">${r.is_active ? "Active" : "Hidden"}</span>`,
      },
    ],
    fields: [
      { key: "title", label: "Banner Heading", required: true },
      { key: "description", label: "Short Description", type: "textarea", required: true },
      { key: "image_url", label: "Banner Image", type: "upload" },
      { key: "cta_label", label: "Primary CTA Label" },
      { key: "cta_url", label: "Primary CTA URL" },
      { key: "secondary_cta_label", label: "Secondary CTA Label" },
      { key: "secondary_cta_url", label: "Secondary CTA URL" },
      { key: "start_date", label: "Start Date", type: "date" },
      { key: "end_date", label: "End Date", type: "date" },
      { key: "display_order", label: "Display Order", type: "number", default: 0 },
      { key: "is_active", label: "Active", type: "checkbox", default: true },
    ],
  });

  mountCrudModule({
    container: faqRoot,
    user,
    moduleKey: "hero-faq",
    title: "FAQ Directory",
    subtitle: "Manage Frequently Asked Questions for Homepage and Contact Us pages.",
    endpoint: "/api/admin/faqs/",
    filters: [
      {
        key: "page_scope",
        options: [
          { value: "all", label: "All Scopes" },
          { value: "home", label: "Homepage" },
          { value: "contact", label: "Contact Page" },
          { value: "both", label: "Both" },
        ],
      },
    ],
    columns: [
      { label: "Order", key: "display_order" },
      { label: "Question", key: "question" },
      { label: "Page Scope", key: "page_scope" },
      {
        label: "Status",
        render: (r) =>
          `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${r.is_active ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-error-container text-error"}">${r.is_active ? "Active" : "Hidden"}</span>`,
      },
    ],
    fields: [
      { key: "question", label: "Question", required: true },
      { key: "answer", label: "Answer", type: "textarea", rows: 4, required: true },
      {
        key: "page_scope",
        label: "Page Scope",
        type: "select",
        default: "both",
        options: [
          { value: "home", label: "Homepage" },
          { value: "contact", label: "Contact Page" },
          { value: "both", label: "Both Pages" },
        ],
      },
      { key: "display_order", label: "Display Order", type: "number", default: 0 },
      { key: "is_active", label: "Active", type: "checkbox", default: true },
    ],
  });

  const btnHero = document.getElementById("tab-hero");
  const btnFaq = document.getElementById("tab-faq");
  btnHero.addEventListener("click", () => {
    heroRoot.classList.remove("hidden");
    faqRoot.classList.add("hidden");
    btnHero.className = "px-4 py-2 rounded-lg bg-primary text-on-primary font-label-md font-semibold";
    btnFaq.className = "px-4 py-2 rounded-lg bg-surface-container text-on-surface font-label-md font-semibold";
  });
  btnFaq.addEventListener("click", () => {
    faqRoot.classList.remove("hidden");
    heroRoot.classList.add("hidden");
    btnFaq.className = "px-4 py-2 rounded-lg bg-primary text-on-primary font-label-md font-semibold";
    btnHero.className = "px-4 py-2 rounded-lg bg-surface-container text-on-surface font-label-md font-semibold";
  });
})();
