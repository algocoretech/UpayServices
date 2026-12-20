import { initAdminShell } from "../components/shell.js";
import { mountCrudModule } from "../components/crud.js";
import { createCandidateDocumentsFormExtension, openCandidateDetailsModal } from "../components/candidate-docs.js";
import { resolveMediaUrl } from "../services/api.js";
import { escapeHtml, formatDate } from "../components/ui.js";

(async () => {
  const ctx = await initAdminShell({ activePageId: "interns", requiredModule: "interns" });
  if (!ctx || ctx.denied) return;

  const crud = mountCrudModule({
    container: document.getElementById("page-root"),
    user: ctx.user,
    moduleKey: "interns",
    title: "Intern Management",
    subtitle: "Super Admin protected intern cohort directory, mentor assignments, and private documents.",
    endpoint: "/api/admin/interns/",
    uploadFolder: "interns",
    useIconActions: true,
    formExtension: createCandidateDocumentsFormExtension({ ownerType: "intern" }),
    onViewClick: (item) =>
      openCandidateDetailsModal({
        ownerType: "intern",
        recordId: item.id,
        initialRecord: item,
      }),
    columns: [
      {
        label: "Intern ID",
        render: (r) => `<span class="font-mono font-semibold text-primary">${escapeHtml(r.intern_code || "—")}</span>`,
      },
      {
        label: "Intern",
        render: (r) =>
          `<div class="flex items-center gap-2.5">${
            r.resolved_photo_url || r.photo_url
              ? `<img src="${escapeHtml(resolveMediaUrl(r.resolved_photo_url || r.photo_url))}" class="w-9 h-9 rounded-full object-cover border border-outline-variant/40 shrink-0" alt="${escapeHtml(r.full_name)}">`
              : `<div class="w-9 h-9 rounded-full bg-surface-container text-on-surface-variant flex items-center justify-center shrink-0"><span class="material-symbols-outlined text-[18px]">person</span></div>`
          }<div><div class="font-semibold">${escapeHtml(r.full_name)}</div><div class="text-caption text-on-surface-variant">${escapeHtml(r.college_course || "—")}</div></div></div>`,
      },
      { label: "Role", key: "internship_role" },
      { label: "Mentor", render: (r) => escapeHtml(r.mentor_name || "—") },
      { label: "Start", render: (r) => formatDate(r.start_date) },
      { label: "End", render: (r) => (r.end_date ? formatDate(r.end_date) : '<span class="text-caption text-on-surface-variant">Ongoing</span>') },
      {
        label: "Docs",
        render: (r) =>
          `<span class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-caption font-semibold bg-surface-container text-on-surface"><span class="material-symbols-outlined text-[14px]">folder</span>${Number(r.document_count || 0)}</span>`,
      },
      {
        label: "Status",
        render: (r) =>
          `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${r.status === "active" ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-surface-container text-on-surface-variant"}">${escapeHtml(String(r.status || "").toUpperCase())}</span>`,
      },
    ],
    fields: (existing) => [
      {
        key: "intern_code",
        label: "Intern ID (Auto-generated YYYYNN)",
        readOnly: true,
        placeholder: existing ? existing.intern_code : "Auto-generated on save (YYYYNN)",
      },
      { key: "full_name", label: "Full Name", required: true },
      { key: "internship_role", label: "Internship Role", required: true },
      { key: "mentor_name", label: "Mentor Name" },
      { key: "college_course", label: "College & Course" },
      { key: "start_date", label: "Start Date", type: "date" },
      { key: "end_date", label: "Completion / End Date (Optional)", type: "date" },
      { key: "email", label: "Email", type: "email" },
      { key: "phone", label: "Contact Number" },
      { key: "photo_url", label: "Profile Photo", type: "upload" },
      { key: "address", label: "Address", type: "textarea" },
      { key: "mentor_notes", label: "Mentor & NOC Notes", type: "textarea" },
      {
        key: "status",
        label: "Status",
        type: "select",
        default: "active",
        options: [
          { value: "active", label: "Active" },
          { value: "completed", label: "Completed" },
          { value: "inactive", label: "Inactive" },
        ],
      },
    ],
  });
})();
