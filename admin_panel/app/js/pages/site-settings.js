import { initAdminShell } from "../components/shell.js";
import { mountCrudModule } from "../components/crud.js";
import { api } from "../services/api.js";
import { escapeHtml, showToast } from "../components/ui.js";

(async () => {
  const ctx = await initAdminShell({ activePageId: "site-settings", requiredModule: "website" });
  if (!ctx || ctx.denied) return;
  const { user } = ctx;

  const siteForm = document.getElementById("site-config-form");
  const cfgResp = await api.get("/api/admin/site-config/");
  const cfg = cfgResp.data || {};
  for (const el of siteForm.elements) {
    if (el.name && cfg[el.name] !== undefined) el.value = cfg[el.name] || "";
  }
  siteForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const payload = {};
    for (const el of siteForm.elements) {
      if (el.name) payload[el.name] = el.value.trim();
    }
    try {
      await api.patch("/api/admin/site-config/", payload);
      showToast("Site configuration updated.");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  const panelLegal = document.getElementById("panel-legal");
  mountCrudModule({
    container: panelLegal,
    user,
    moduleKey: "website",
    title: "Legal Policies",
    subtitle: "Draft legal policies and manage Super Admin publish approval. Policies with placeholders remain locked in Draft / Pending Review state.",
    endpoint: "/api/admin/legal-policies/",
    columns: [
      { label: "Title", key: "title" },
      { label: "Slug", key: "slug" },
      { label: "Effective Date", render: (r) => escapeHtml(r.effective_date || "Pending") },
      {
        label: "Publish Status",
        render: (r) => {
          if (r.is_approved && r.is_published && !r.has_unresolved_placeholders) {
            return `<span class="px-2 py-0.5 rounded-full text-caption font-semibold bg-secondary-fixed text-on-secondary-fixed">Published</span>`;
          }
          if (r.has_unresolved_placeholders) {
            const count = (r.unresolved_items || []).length;
            return `<span class="px-2 py-0.5 rounded-full text-caption font-semibold bg-error-container text-error">Draft (${count} Unresolved)</span>`;
          }
          if (!r.effective_date) {
            return `<span class="px-2 py-0.5 rounded-full text-caption font-semibold bg-tertiary-fixed text-on-tertiary-fixed-variant">Pending Effective Date</span>`;
          }
          return `<span class="px-2 py-0.5 rounded-full text-caption font-semibold bg-tertiary-fixed text-on-tertiary-fixed-variant">Pending Approval</span>`;
        },
      },
      {
        label: "Approval",
        render: (r) => {
          if (user.role !== "super_admin") {
            return `<span class="text-caption text-on-surface-variant">Super Admin Gate</span>`;
          }
          if (r.is_published) {
            return `<button type="button" data-approve-policy="${r.id}" data-pub="0" class="px-2.5 py-1 rounded bg-surface-container text-on-surface text-label-sm font-semibold">Unpublish</button>`;
          }
          if (r.has_unresolved_placeholders || !r.effective_date) {
            return `<span class="text-caption text-on-surface-variant">Complete draft &amp; date first</span>`;
          }
          return `<button type="button" data-approve-policy="${r.id}" data-pub="1" class="px-2.5 py-1 rounded bg-primary-fixed text-primary text-label-sm font-semibold">Approve &amp; Publish</button>`;
        },
      },
    ],
    onAfterRender: (_items, reload) => {
      panelLegal.querySelectorAll("[data-approve-policy]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const pub = btn.dataset.pub === "1";
          try {
            await api.post(`/api/admin/legal-policies/${btn.dataset.approvePolicy}/approve/`, {
              is_approved: pub,
              is_published: pub,
            });
            showToast(pub ? "Policy approved and published." : "Policy unpublished.");
            reload();
          } catch (err) {
            showToast(err.message, "error");
          }
        });
      });
    },
    fields: [
      { key: "title", label: "Policy Title", required: true },
      { key: "effective_date", label: "Effective Date", type: "date" },
      { key: "body_html", label: "Policy Content (HTML)", type: "textarea", rows: 8, required: true },
    ],
  });

  mountCrudModule({
    container: document.getElementById("panel-registrations"),
    user,
    moduleKey: "website",
    title: "Registrations & Certifications",
    subtitle: "Manage public-approved company registrations and compliance certificates.",
    endpoint: "/api/admin/registrations/",
    uploadFolder: "registrations",
    columns: [
      { label: "Name", key: "name" },
      { label: "Authority", key: "issuing_authority" },
      { label: "Reg. Number", key: "registration_number" },
      {
        label: "Public Approved",
        render: (r) =>
          `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${r.is_public_approved && r.is_active ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-surface-container text-on-surface-variant"}">${r.is_public_approved ? "Approved" : "Internal Only"}</span>`,
      },
    ],
    fields: [
      { key: "name", label: "Registration Name", required: true },
      { key: "issuing_authority", label: "Issuing Authority", required: true },
      { key: "registration_number", label: "Registration Number" },
      { key: "status_label", label: "Status Label" },
      { key: "document_url", label: "Document URL / Upload", type: "upload" },
      { key: "display_order", label: "Display Order", type: "number", default: 0 },
      { key: "is_public_approved", label: "Public Approved", type: "checkbox", default: false },
      { key: "is_active", label: "Active", type: "checkbox", default: true },
    ],
  });

  mountCrudModule({
    container: document.getElementById("panel-stats"),
    user,
    moduleKey: "website",
    title: "Company Statistics",
    subtitle: "Verified operational metrics displayed on the Public About Us page.",
    endpoint: "/api/admin/stats/",
    columns: [
      { label: "Order", key: "display_order" },
      { label: "Label", key: "label" },
      { label: "Value", key: "value" },
      { label: "Context", key: "date_context" },
      {
        label: "Verified",
        render: (r) =>
          `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${r.is_verified && r.is_active ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-surface-container text-on-surface-variant"}">${r.is_verified ? "Verified" : "Pending"}</span>`,
      },
    ],
    fields: [
      { key: "label", label: "Metric Label", required: true },
      { key: "value", label: "Metric Value (e.g. 15,000+)", required: true },
      { key: "date_context", label: "Date Context" },
      { key: "display_order", label: "Display Order", type: "number", default: 0 },
      { key: "is_verified", label: "Verified for Public Display", type: "checkbox", default: false },
      { key: "is_active", label: "Active", type: "checkbox", default: true },
    ],
  });

  mountCrudModule({
    container: document.getElementById("panel-seo"),
    user,
    moduleKey: "website",
    title: "Public Website SEO Metadata",
    subtitle: "Manage meta tags strictly for Public Website routes (Admin Panel remains noindex, nofollow).",
    endpoint: "/api/admin/seo/",
    columns: [
      { label: "Page Key", key: "page_key" },
      { label: "Meta Title", key: "meta_title" },
      { label: "Robots Directive", key: "robots_directive" },
    ],
    fields: [
      { key: "page_key", label: "Public Page Key (e.g. home, about, services)", required: true },
      { key: "meta_title", label: "Meta Title", required: true },
      { key: "meta_description", label: "Meta Description", type: "textarea", required: true },
      { key: "canonical_url", label: "Canonical URL" },
      { key: "robots_directive", label: "Robots Directive", default: "index, follow" },
    ],
  });

  const panels = {
    site: document.getElementById("panel-site"),
    legal: panelLegal,
    registrations: document.getElementById("panel-registrations"),
    stats: document.getElementById("panel-stats"),
    seo: document.getElementById("panel-seo"),
  };
  document.querySelectorAll(".tab-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.tab;
      Object.entries(panels).forEach(([k, el]) => el.classList.toggle("hidden", k !== target));
      document.querySelectorAll(".tab-btn").forEach((b) => {
        b.className = b === btn
          ? "tab-btn px-4 py-2 rounded-lg bg-primary text-on-primary font-label-md font-semibold"
          : "tab-btn px-4 py-2 rounded-lg bg-surface-container text-on-surface font-label-md font-semibold";
      });
    });
  });
})();
