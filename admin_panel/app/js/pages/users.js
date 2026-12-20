import { MODULE_SUPPORTED_ACTIONS, ROLE_DEFAULT_PERMISSIONS, initAdminShell } from "../components/shell.js";
import { mountCrudModule } from "../components/crud.js";
import { api } from "../services/api.js";
import { escapeHtml, formatDateTime, showToast } from "../components/ui.js";

const MATRIX_MODULES = [
  { id: "dashboard", name: "Dashboard", protected: false },
  { id: "website", name: "Website, Services, Legal & SiteConfig", protected: false },
  { id: "hero-faq", name: "Hero & FAQ Management", protected: false },
  { id: "announcements", name: "Announcement Management", protected: false },
  { id: "offers", name: "Offers Management", protected: false },
  { id: "testimonials", name: "Testimonials Management", protected: false },
  { id: "leadership", name: "Leadership & Team", protected: false },
  { id: "gallery", name: "Gallery Management", protected: false },
  { id: "branches", name: "Branch Management", protected: false },
  { id: "employees", name: "Employee Management", protected: true },
  { id: "interns", name: "Intern Management", protected: true },
  { id: "customers", name: "Customer & Inquiry Management", protected: false },
  { id: "certificates", name: "Certificate & Letter Management", protected: true },
  { id: "tools", name: "Tools Portal", protected: false },
  { id: "tools-users", name: "Tools Users", protected: false },
  { id: "user-roles", name: "User & Access Roles", protected: true },
  { id: "admin-control", name: "Administrative Control", protected: true },
];

const PERMISSION_ACTIONS = [
  { key: "view", label: "View" },
  { key: "add", label: "Create" },
  { key: "edit", label: "Edit" },
  { key: "manage", label: "Delete" },
  { key: "export", label: "Export" },
];

function computeRoleBaseline(role) {
  const defaults = ROLE_DEFAULT_PERMISSIONS[role] || ROLE_DEFAULT_PERMISSIONS.staff;
  if (role === "staff") {
    return Object.fromEntries(
      MATRIX_MODULES.map((m) => [
        m.id,
        m.protected || m.id === "tools" || m.id === "tools-users" || m.id === "user-roles" ? [] : ["view"],
      ])
    );
  }
  return Object.fromEntries(MATRIX_MODULES.map((m) => [m.id, [...(defaults[m.id] || [])]]));
}

function sameActions(a = [], b = []) {
  const sa = [...new Set(a)].sort();
  const sb = [...new Set(b)].sort();
  return sa.length === sb.length && sa.every((v, idx) => v === sb[idx]);
}

function createUserFormExtension() {
  return ({ form, extensionEl, existing, clearPasswordInputs }) => {
    const initialRole = existing?.role || "staff";
    const initialEffective = existing?.effective_permissions || computeRoleBaseline(initialRole);

    extensionEl.innerHTML = `
      <div class="space-y-3">
        ${
          !existing
            ? `<div class="p-3 rounded-xl bg-primary-fixed/40 border border-primary/20 text-caption text-on-surface">
                Creates the Firebase Authentication account on the server with email verification required and links its Firebase UID automatically. After verifying email and signing in, the user can update their password in Profile Settings.
              </div>`
            : ""
        }
        <div data-perms-wrap class="space-y-2.5">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h4 class="text-label-sm font-bold text-on-surface">Per-User Module Permissions</h4>
              <p data-perms-subtitle class="text-caption text-on-surface-variant">Customize access for this user. Role defaults apply unless overridden below.</p>
            </div>
            <button type="button" id="reset-role-perms-btn" class="px-3 py-1.5 rounded-lg bg-surface-container hover:bg-surface-container-high text-label-sm font-semibold text-on-surface transition-colors">
              Reset to Role Defaults
            </button>
          </div>
          <div class="border border-outline-variant/50 rounded-xl overflow-x-auto bg-surface-container-low">
            <table class="w-full text-left border-collapse text-caption">
              <thead>
                <tr class="border-b border-surface-container text-on-surface-variant uppercase">
                  <th class="py-2 px-3">Module</th>
                  ${PERMISSION_ACTIONS.map((a) => `<th class="py-2 px-2 text-center">${escapeHtml(a.label)}</th>`).join("")}
                </tr>
              </thead>
              <tbody class="divide-y divide-surface-container">
                ${MATRIX_MODULES.map((m) => {
                  const supported = MODULE_SUPPORTED_ACTIONS[m.id] || ["view"];
                  const allowed = Array.isArray(initialEffective[m.id]) ? initialEffective[m.id] : [];
                  return `
                    <tr>
                      <td class="py-2 px-3 font-medium text-on-surface">
                        <span>${escapeHtml(m.name)}</span>
                        ${m.protected ? '<span class="ml-1 px-1.5 py-0.5 rounded bg-tertiary-fixed text-tertiary text-[10px] font-semibold">Protected</span>' : ""}
                      </td>
                      ${PERMISSION_ACTIONS.map((act) => {
                        if (!supported.includes(act.key)) {
                          return `<td class="py-2 px-2 text-center text-outline-variant">&mdash;</td>`;
                        }
                        return `
                          <td class="py-2 px-2 text-center">
                            <input type="checkbox" data-perm-mod="${escapeHtml(m.id)}" data-perm-act="${escapeHtml(act.key)}" ${allowed.includes(act.key) ? "checked" : ""} aria-label="${escapeHtml(m.name)} ${escapeHtml(act.label)}" class="w-4 h-4 text-primary rounded cursor-pointer">
                          </td>
                        `;
                      }).join("")}
                    </tr>
                  `;
                }).join("")}
              </tbody>
            </table>
          </div>
        </div>
        <div data-superadmin-perms-note class="hidden p-3 rounded-xl bg-secondary-fixed/50 border border-secondary/30 text-caption text-on-surface">
          Super Admin accounts always have unrestricted access across all modules and governance controls.
        </div>
      </div>
    `;

    const roleSelect = form.elements.role;
    const permsWrap = extensionEl.querySelector("[data-perms-wrap]");
    const permsSubtitle = extensionEl.querySelector("[data-perms-subtitle]");
    const superAdminNote = extensionEl.querySelector("[data-superadmin-perms-note]");
    let lastRole = initialRole;

    function applyCheckboxesFromMap(permMap) {
      MATRIX_MODULES.forEach((m) => {
        const supported = MODULE_SUPPORTED_ACTIONS[m.id] || [];
        const acts = Array.isArray(permMap[m.id]) ? permMap[m.id] : [];
        supported.forEach((actKey) => {
          const cb = extensionEl.querySelector(`[data-perm-mod="${m.id}"][data-perm-act="${actKey}"]`);
          if (cb) cb.checked = acts.includes(actKey);
        });
      });
    }

    function syncRoleUi({ resetCheckboxes = false } = {}) {
      const role = roleSelect?.value || "staff";
      const isSuperAdmin = role === "super_admin";
      permsWrap.classList.toggle("hidden", isSuperAdmin);
      superAdminNote.classList.toggle("hidden", !isSuperAdmin);
      if (permsSubtitle) {
        permsSubtitle.textContent =
          role === "admin"
            ? "Defaults shown for Admin role. Check or uncheck any module action to grant or restrict access for this specific admin."
            : "Grant only the modules and actions this staff user needs.";
      }
      if (resetCheckboxes && !isSuperAdmin) {
        applyCheckboxesFromMap(computeRoleBaseline(role));
      }
      lastRole = role;
    }

    roleSelect?.addEventListener("change", () => {
      const newRole = roleSelect.value;
      syncRoleUi({ resetCheckboxes: newRole !== lastRole });
    });
    extensionEl.querySelector("#reset-role-perms-btn")?.addEventListener("click", () => {
      const role = roleSelect?.value || "staff";
      if (role !== "super_admin") {
        applyCheckboxesFromMap(ROLE_DEFAULT_PERMISSIONS[role] || ROLE_DEFAULT_PERMISSIONS.staff);
        showToast("Reset checkboxes to default role permissions.", "info");
      }
    });
    syncRoleUi({ resetCheckboxes: false });

    function collectModulePermissions() {
      const role = roleSelect?.value || "staff";
      if (role === "super_admin") {
        return {};
      }
      const roleDefaults = ROLE_DEFAULT_PERMISSIONS[role] || ROLE_DEFAULT_PERMISSIONS.staff;
      const perms = {};
      MATRIX_MODULES.forEach((m) => {
        const supported = MODULE_SUPPORTED_ACTIONS[m.id] || [];
        const acts = [];
        supported.forEach((actKey) => {
          const cb = extensionEl.querySelector(`[data-perm-mod="${m.id}"][data-perm-act="${actKey}"]`);
          if (cb?.checked) acts.push(actKey);
        });
        if (role === "staff") {
          if (acts.length) perms[m.id] = acts;
        } else {
          // For Admin, persist every module whose effective permissions differ from default Admin permissions
          // (including explicit [] when restricting a default module).
          const defActs = roleDefaults[m.id] || [];
          if (!sameActions(acts, defActs)) {
            perms[m.id] = acts;
          }
        }
      });
      return perms;
    }

    return {
      validateBeforeSave() {
        if (!existing) {
          const pwd = form.elements.password?.value || "";
          const cnf = form.elements.confirm_password?.value || "";
          if (!pwd || !cnf) {
            clearPasswordInputs();
            showToast("Initial password and confirm password are required.", "error");
            return false;
          }
          if (pwd !== cnf) {
            clearPasswordInputs();
            showToast("Initial password and confirm password do not match.", "error");
            form.elements.password?.focus();
            return false;
          }
          if (pwd.length < 8 || !pwd.trim() || !/[A-Za-z]/.test(pwd) || !/\d/.test(pwd)) {
            clearPasswordInputs();
            showToast("Initial password must be at least 8 characters and include letters and numbers.", "error");
            form.elements.password?.focus();
            return false;
          }
        }
        return true;
      },
      mutatePayload(payload) {
        payload.module_permissions = collectModulePermissions();
      },
    };
  };
}

(async () => {
  const ctx = await initAdminShell({ activePageId: "user-roles", requiredModule: "user-roles" });
  if (!ctx || ctx.denied) return;
  const { user } = ctx;

  const root = document.getElementById("page-root");
  root.innerHTML = `
    <div class="space-y-space-lg">
      <div class="bg-surface-container-lowest p-4 rounded-xl shadow-sm flex flex-wrap gap-2">
        <button data-utab="users" type="button" class="utab px-4 py-2 rounded-lg bg-primary text-on-primary font-label-md font-semibold">User Management</button>
        <button data-utab="matrix" type="button" class="utab px-4 py-2 rounded-lg bg-surface-container text-on-surface font-label-md font-semibold">Roles &amp; Permissions Matrix</button>
        <button data-utab="requests" type="button" class="utab px-4 py-2 rounded-lg bg-surface-container text-on-surface font-label-md font-semibold">Permission Change Requests</button>
      </div>
      <div id="users-crud-root"></div>
      <section id="roles-matrix-root" class="hidden bg-surface-container-lowest p-space-lg rounded-xl shadow-sm space-y-4">
        <h2 class="font-headline-sm text-headline-sm font-bold">Role Authority Boundaries (15 Modules)</h2>
        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse text-body-sm">
            <thead>
              <tr class="border-b border-surface-container text-caption uppercase text-on-surface-variant">
                <th class="py-3 px-4">Module</th>
                <th class="py-3 px-4">Super Admin</th>
                <th class="py-3 px-4">Admin</th>
                <th class="py-3 px-4">Staff</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-surface-container-low">
              ${MATRIX_MODULES.map((m) => `
                <tr>
                  <td class="py-3 px-4 font-medium">${escapeHtml(m.name)} ${m.protected ? '<span class="ml-1 px-1.5 py-0.5 rounded bg-tertiary-fixed text-tertiary text-caption font-semibold">Protected</span>' : ""}</td>
                  <td class="py-3 px-4 text-secondary font-semibold">Full Access</td>
                  <td class="py-3 px-4">${m.id === "user-roles" ? "View / Permission Requests" : m.protected ? "No Access" : "View / Add / Edit / Request Delete"}</td>
                  <td class="py-3 px-4">${m.protected ? "No Access" : "Granular per-user permissions"}</td>
                </tr>
              `).join("")}
            </tbody>
          </table>
        </div>
      </section>
      <section id="perm-requests-root" class="hidden bg-surface-container-lowest p-space-lg rounded-xl shadow-sm space-y-4">
        <div class="flex items-center justify-between">
          <h2 class="font-headline-sm text-headline-sm font-bold">Permission Change Requests</h2>
        </div>
        <div id="perm-req-list" class="overflow-x-auto"></div>
      </section>
    </div>
  `;

  mountCrudModule({
    container: document.getElementById("users-crud-root"),
    user,
    moduleKey: "user-roles",
    title: "Authorized Admin Panel Users",
    subtitle: "Super Admin provisions Firebase Authentication accounts and per-user RBAC permissions securely on the backend.",
    endpoint: "/api/admin/users/",
    uploadFolder: "admin_users",
    hideAddButton: user.role !== "super_admin",
    hideEditAction: user.role !== "super_admin",
    formExtension: createUserFormExtension(),
    columns: [
      { label: "User ID", key: "user_code" },
      {
        label: "User",
        render: (r) => `<div><div class="font-semibold">${escapeHtml(r.full_name)}</div><div class="text-caption text-on-surface-variant">${escapeHtml(r.email)}</div></div>`,
      },
      { label: "Mobile", key: "mobile_number" },
      {
        label: "Role & Overrides",
        render: (r) => {
          const customCount = r.role !== "super_admin" && r.module_permissions ? Object.keys(r.module_permissions).length : 0;
          return `<div class="flex flex-wrap items-center gap-1.5">
            <span class="px-2 py-0.5 rounded bg-primary-fixed text-primary text-caption font-semibold">${escapeHtml(r.role.replace("_", " ").toUpperCase())}</span>
            ${customCount ? `<span class="px-2 py-0.5 rounded bg-tertiary-fixed text-tertiary text-caption font-semibold">${customCount} Custom</span>` : ""}
          </div>`;
        },
      },
      { label: "Last Login", render: (r) => formatDateTime(r.last_login_at) },
      {
        label: "Status",
        render: (r) => `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${r.is_active ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-error-container text-error"}">${r.is_active ? "Active" : "Disabled"}</span>`,
      },
    ],
    fields: (existing) => [
      ...(existing
        ? [
            { key: "user_code", label: "User ID", readOnly: true },
            { key: "user_uid", label: "Firebase UID", readOnly: true },
          ]
        : []),
      { key: "full_name", label: "Full Name", required: true },
      { key: "email", label: "Email Address", type: "email", required: true },
      ...(!existing
        ? [
            {
              key: "password",
              label: "Initial Password",
              type: "password",
              required: true,
              minLength: 8,
              placeholder: "At least 8 characters with letters and numbers",
            },
            {
              key: "confirm_password",
              label: "Confirm Password",
              type: "password",
              required: true,
              minLength: 8,
              placeholder: "Re-enter initial password",
            },
          ]
        : []),
      { key: "mobile_number", label: "Mobile Number" },
      {
        key: "role",
        label: "Assigned Role",
        type: "select",
        default: "staff",
        options:
          user.role === "super_admin"
            ? [
                { value: "staff", label: "Staff" },
                { value: "admin", label: "Admin" },
                { value: "super_admin", label: "Super Admin" },
              ]
            : [{ value: "staff", label: "Staff" }],
      },
      { key: "is_active", label: "Account Active", type: "checkbox", default: true },
    ],
  });

  async function loadPermRequests() {
    const resp = await api.get("/api/admin/permission-requests/");
    const rows = resp.results || [];
    const wrap = document.getElementById("perm-req-list");
    wrap.innerHTML = rows.length
      ? `<table class="w-full text-left border-collapse text-body-sm">
          <thead><tr class="border-b border-surface-container text-caption uppercase text-on-surface-variant">
            <th class="py-3 px-4">Code</th><th class="py-3 px-4">Requested By</th><th class="py-3 px-4">Target User</th><th class="py-3 px-4">Change</th><th class="py-3 px-4">Status</th><th class="py-3 px-4 text-right">Action</th>
          </tr></thead>
          <tbody class="divide-y divide-surface-container-low">
            ${rows
              .map(
                (r) => `<tr>
                <td class="py-3 px-4 font-mono">${escapeHtml(r.request_code)}</td>
                <td class="py-3 px-4">${escapeHtml(r.requested_by_name)}</td>
                <td class="py-3 px-4">${escapeHtml(r.target_user_name)}</td>
                <td class="py-3 px-4">${escapeHtml(r.requested_change)}</td>
                <td class="py-3 px-4">${escapeHtml(r.status.toUpperCase())}</td>
                <td class="py-3 px-4 text-right space-x-1">
                  ${user.role === "super_admin" && r.status === "pending" ? `<button data-pdec="${r.id}:approve" class="px-2.5 py-1 rounded bg-secondary text-on-secondary text-caption font-semibold">Approve</button><button data-pdec="${r.id}:reject" class="px-2.5 py-1 rounded bg-error-container text-error text-caption font-semibold">Reject</button>` : "—"}
                </td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>`
      : `<p class="text-body-sm text-on-surface-variant py-4">No permission change requests submitted.</p>`;

    wrap.querySelectorAll("[data-pdec]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const [id, dec] = btn.dataset.pdec.split(":");
        await api.post(`/api/admin/permission-requests/${id}/${dec}/`, {});
        showToast(`Permission request ${dec}d.`);
        loadPermRequests();
      });
    });
  }

  document.querySelectorAll(".utab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".utab").forEach((b) => {
        b.classList.remove("bg-primary", "text-on-primary");
        b.classList.add("bg-surface-container", "text-on-surface");
      });
      btn.classList.add("bg-primary", "text-on-primary");
      btn.classList.remove("bg-surface-container", "text-on-surface");

      const t = btn.dataset.utab;
      document.getElementById("users-crud-root").classList.toggle("hidden", t !== "users");
      document.getElementById("roles-matrix-root").classList.toggle("hidden", t !== "matrix");
      document.getElementById("perm-requests-root").classList.toggle("hidden", t !== "requests");
      if (t === "requests") loadPermRequests();
    });
  });
})();
