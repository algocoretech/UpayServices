import { initAdminShell } from "../components/shell.js";
import { mountCrudModule } from "../components/crud.js";
import { escapeHtml } from "../components/ui.js";

(async () => {
  const ctx = await initAdminShell({ activePageId: "branches", requiredModule: "branches" });
  if (!ctx || ctx.denied) return;

  mountCrudModule({
    container: document.getElementById("page-root"),
    user: ctx.user,
    moduleKey: "branches",
    title: "Branch Management",
    subtitle: "Manage UPAY SERVICES facilitation desks and branch locations.",
    endpoint: "/api/admin/branches/",
    uploadFolder: "branches",
    columns: [
      { label: "Code", key: "code" },
      { label: "Branch Name", key: "name" },
      { label: "City / State", render: (r) => `${escapeHtml(r.city)}, ${escapeHtml(r.state)}` },
      { label: "Phone", key: "phone" },
      { label: "Hours", key: "working_hours" },
      {
        label: "Status",
        render: (r) =>
          `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${r.is_active ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-error-container text-error"}">${r.is_active ? "Active" : "Hidden"}</span>`,
      },
    ],
    fields: [
      { key: "name", label: "Branch Name", required: true },
      { key: "code", label: "Branch Code (e.g. BR-GGN-01)" },
      { key: "address_line", label: "Address Line", required: true },
      { key: "locality", label: "Locality" },
      { key: "city", label: "City", required: true },
      { key: "state", label: "State", required: true },
      { key: "pin_code", label: "PIN Code" },
      { key: "phone", label: "Phone" },
      { key: "whatsapp", label: "WhatsApp" },
      { key: "email", label: "Branch Email", type: "email" },
      { key: "working_hours", label: "Working Hours" },
      { key: "weekly_off", label: "Weekly Off" },
      { key: "map_url", label: "Google Maps URL", type: "url" },
      { key: "public_contact_person", label: "Public Contact Person" },
      { key: "display_order", label: "Display Order", type: "number", default: 0 },
      { key: "is_active", label: "Active", type: "checkbox", default: true },
    ],
  });
})();
