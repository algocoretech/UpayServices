import { initAdminShell } from "../components/shell.js";
import { mountCrudModule } from "../components/crud.js";
import { createCandidateDocumentsFormExtension, openCandidateDetailsModal } from "../components/candidate-docs.js";
import { resolveMediaUrl } from "../services/api.js";
import { escapeHtml, formatDate } from "../components/ui.js";

(async () => {
  const ctx = await initAdminShell({ activePageId: "employees", requiredModule: "employees" });
  if (!ctx || ctx.denied) return;

  mountCrudModule({
    container: document.getElementById("page-root"),
    user: ctx.user,
    moduleKey: "employees",
    title: "Employee Management",
    subtitle: "Super Admin protected staff registry, profile photos, and private verification documents.",
    endpoint: "/api/admin/employees/",
    uploadFolder: "employees",
    useIconActions: true,
    formExtension: createCandidateDocumentsFormExtension({ ownerType: "employee" }),
    onViewClick: (item) =>
      openCandidateDetailsModal({
        ownerType: "employee",
        recordId: item.id,
        initialRecord: item,
      }),
    columns: [
      {
        label: "Employee ID",
        render: (r) => `<span class="font-mono font-semibold text-primary">${escapeHtml(r.employee_code || "—")}</span>`,
      },
      {
        label: "Employee",
        render: (r) =>
          `<div class="flex items-center gap-2.5">${
            r.resolved_photo_url || r.photo_url
              ? `<img src="${escapeHtml(resolveMediaUrl(r.resolved_photo_url || r.photo_url))}" class="w-9 h-9 rounded-full object-cover border border-outline-variant/40 shrink-0" alt="${escapeHtml(r.full_name)}">`
              : `<div class="w-9 h-9 rounded-full bg-surface-container text-on-surface-variant flex items-center justify-center shrink-0"><span class="material-symbols-outlined text-[18px]">person</span></div>`
          }<div><div class="font-semibold">${escapeHtml(r.full_name)}</div><div class="text-caption text-on-surface-variant">${escapeHtml(r.email || "—")}</div></div></div>`,
      },
      { label: "Designation", key: "designation" },
      { label: "Department", key: "department" },
      { label: "Joined", render: (r) => formatDate(r.joining_date) },
      {
        label: "Docs",
        render: (r) =>
          `<span class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-caption font-semibold bg-surface-container text-on-surface"><span class="material-symbols-outlined text-[14px]">folder</span>${Number(r.document_count || 0)}</span>`,
      },
      {
        label: "Status",
        render: (r) =>
          `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${r.status === "active" ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-error-container text-error"}">${escapeHtml(String(r.status || "").toUpperCase())}</span>`,
      },
    ],
    fields: (existing) => [
      ...(existing
        ? [
            {
              key: "employee_code",
              label: "Employee ID",
              readOnly: true,
            },
          ]
        : []),
      { key: "full_name", label: "Full Name", required: true },
      { key: "designation", label: "Designation", required: true },
      { key: "department", label: "Department" },
      { key: "joining_date", label: "Joining Date", type: "date" },
      { key: "email", label: "Official Email", type: "email" },
      { key: "phone", label: "Contact Number" },
      { key: "photo_url", label: "Profile Photo", type: "upload" },
      { key: "address", label: "Address", type: "textarea" },
      { key: "verification_notes", label: "Verification / Compliance Notes", type: "textarea" },
      {
        key: "status",
        label: "Status",
        type: "select",
        default: "active",
        options: [
          { value: "active", label: "Active" },
          { value: "inactive", label: "Inactive" },
        ],
      },
    ],
  });
})();
