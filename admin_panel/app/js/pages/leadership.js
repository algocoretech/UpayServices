import { initAdminShell } from "../components/shell.js";
import { mountCrudModule } from "../components/crud.js";
import { escapeHtml } from "../components/ui.js";

(async () => {
  const ctx = await initAdminShell({ activePageId: "leadership", requiredModule: "leadership" });
  if (!ctx || ctx.denied) return;

  mountCrudModule({
    container: document.getElementById("page-root"),
    user: ctx.user,
    moduleKey: "leadership",
    title: "Leadership & Team Management",
    subtitle: "Manage leadership and team members shown on the Public About Us page (requires publish consent).",
    endpoint: "/api/admin/team/",
    uploadFolder: "team",
    columns: [
      { label: "Order", key: "display_order" },
      { label: "Name", key: "name" },
      { label: "Designation", key: "designation" },
      { label: "Department", key: "department" },
      { label: "Tier", key: "tier" },
      {
        label: "Consent",
        render: (r) =>
          `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${r.has_publish_consent ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-tertiary-fixed text-on-tertiary-fixed-variant"}">${r.has_publish_consent ? "Approved" : "Pending"}</span>`,
      },
      {
        label: "Status",
        render: (r) =>
          `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${r.is_active ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-error-container text-error"}">${r.is_active ? "Active" : "Hidden"}</span>`,
      },
    ],
    fields: [
      { key: "name", label: "Full Name", required: true },
      { key: "designation", label: "Designation", required: true },
      { key: "department", label: "Department" },
      {
        key: "tier",
        label: "Member Tier",
        type: "select",
        default: "member",
        options: [
          { value: "founder", label: "Founder / CEO" },
          { value: "leadership", label: "Leadership Team" },
          { value: "member", label: "Team Member" },
        ],
      },
      { key: "short_bio", label: "Short Bio", type: "textarea" },
      { key: "linkedin_url", label: "LinkedIn Profile URL", type: "url" },
      { key: "display_order", label: "Display Order", type: "number", default: 0 },
      { key: "has_publish_consent", label: "Publish Consent Granted", type: "checkbox", default: false },
      { key: "is_active", label: "Active", type: "checkbox", default: true },
    ],
  });
})();
