import { initAdminShell } from "../components/shell.js";
import { mountCrudModule } from "../components/crud.js";
import { api } from "../services/api.js";
import { escapeHtml, showToast } from "../components/ui.js";

(async () => {
  const ctx = await initAdminShell({ activePageId: "services", requiredModule: "website" });
  if (!ctx || ctx.denied) return;
  const { user } = ctx;

  const catResp = await api.get("/api/admin/categories/?all=1");
  const categories = catResp.results || [];
  const catOptions = categories.map((c) => ({ value: c.id, label: c.name }));

  const svcRoot = document.getElementById("services-root");
  const catRoot = document.getElementById("categories-root");

  mountCrudModule({
    container: svcRoot,
    user,
    moduleKey: "website",
    title: "Services Catalogue",
    subtitle: "Manage public services, categories, featured homepage spotlight, and detail pages.",
    endpoint: "/api/admin/services/",
    uploadFolder: "services",
    filters: [
      {
        key: "category",
        options: [{ value: "all", label: "All Categories" }, ...catOptions],
      },
    ],
    columns: [
      { label: "Order", key: "display_order" },
      {
        label: "Service",
        render: (r) =>
          `<div><span class="font-semibold text-on-surface">${escapeHtml(r.name)}</span><div class="text-caption text-on-surface-variant">${escapeHtml(r.service_code || r.slug)}</div></div>`,
      },
      { label: "Category", key: "category_name" },
      {
        label: "Featured",
        render: (r) =>
          `<button type="button" data-toggle-feat="${r.id}" class="px-2.5 py-0.5 rounded-full text-caption font-semibold ${r.is_featured ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-surface-container text-on-surface-variant"}">${r.is_featured ? "Featured" : "Standard"}</button>`,
      },
      {
        label: "Status",
        render: (r) =>
          `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${r.is_active ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-error-container text-error"}">${r.is_active ? "Active" : "Hidden"}</span>`,
      },
    ],
    onAfterRender: (_items, reload) => {
      svcRoot.querySelectorAll("[data-toggle-feat]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            await api.patch(`/api/admin/services/${btn.dataset.toggleFeat}/toggle-featured/`, {});
            showToast("Featured spotlight updated.");
            reload();
          } catch (err) {
            showToast(err.message, "error");
          }
        });
      });
    },
    fields: () => [
      { key: "category", label: "Service Category", type: "select", required: true, options: catOptions },
      { key: "name", label: "Service Name", required: true },
      { key: "slug", label: "URL Slug (auto-generated if blank)" },
      { key: "service_code", label: "Service Code (e.g. SRV-101)" },
      { key: "short_description", label: "Short Description", type: "textarea", required: true },
      { key: "image_url", label: "Banner Image", type: "upload" },
      { key: "cta_label", label: "CTA Button Label", default: "Know More" },
      { key: "turnaround_note", label: "Turnaround Note" },
      { key: "processing_time", label: "Processing Time" },
      { key: "introduction", label: "Detail Page Introduction", type: "textarea" },
      { key: "eligibility", label: "Eligibility Criteria", type: "textarea" },
      { key: "required_documents", label: "Required Documents", type: "textarea" },
      { key: "process_steps", label: "Process Steps", type: "textarea" },
      { key: "fees_note", label: "Fees Note", type: "textarea" },
      { key: "display_order", label: "Display Order", type: "number", default: 0 },
      { key: "has_detail_page", label: "Enable Detail Page", type: "checkbox", default: false },
      { key: "is_featured", label: "Featured on Homepage", type: "checkbox", default: false },
      { key: "is_active", label: "Published (Active)", type: "checkbox", default: true },
    ],
  });

  mountCrudModule({
    container: catRoot,
    user,
    moduleKey: "website",
    title: "Service Categories",
    subtitle: "Organize service catalogue groups and display ordering.",
    endpoint: "/api/admin/categories/",
    columns: [
      { label: "Order", key: "display_order" },
      { label: "Category Name", key: "name" },
      { label: "Slug", key: "slug" },
      { label: "Services", key: "service_count" },
      {
        label: "Status",
        render: (r) =>
          `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${r.is_active ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-error-container text-error"}">${r.is_active ? "Active" : "Hidden"}</span>`,
      },
    ],
    fields: [
      { key: "name", label: "Category Name", required: true },
      { key: "slug", label: "Slug (auto-generated if blank)" },
      { key: "icon_name", label: "Material Icon Name", default: "category" },
      { key: "description", label: "Description", type: "textarea" },
      { key: "display_order", label: "Display Order", type: "number", default: 0 },
      { key: "is_active", label: "Active", type: "checkbox", default: true },
    ],
  });

  const btnSvc = document.getElementById("tab-services-btn");
  const btnCat = document.getElementById("tab-categories-btn");
  btnSvc.addEventListener("click", () => {
    svcRoot.classList.remove("hidden");
    catRoot.classList.add("hidden");
    btnSvc.className = "px-4 py-2 rounded-lg bg-primary text-on-primary font-label-md font-semibold";
    btnCat.className = "px-4 py-2 rounded-lg bg-surface-container text-on-surface font-label-md font-semibold";
  });
  btnCat.addEventListener("click", () => {
    catRoot.classList.remove("hidden");
    svcRoot.classList.add("hidden");
    btnCat.className = "px-4 py-2 rounded-lg bg-primary text-on-primary font-label-md font-semibold";
    btnSvc.className = "px-4 py-2 rounded-lg bg-surface-container text-on-surface font-label-md font-semibold";
  });
})();
