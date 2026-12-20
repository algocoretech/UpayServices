import { canAccessModule, initAdminShell } from "../components/shell.js";
import { mountCrudModule } from "../components/crud.js";
import { api } from "../services/api.js";
import { escapeHtml, formatDateTime, showToast } from "../components/ui.js";

function createToolsUserFormExtension() {
  return ({ form, extensionEl, existing, clearPasswordInputs }) => {
    const modeSelect = form.elements.provisioning_mode;
    const pwdInput = form.elements.password;
    const cnfInput = form.elements.confirm_password;
    const pwdWrap = pwdInput?.closest("div.relative")?.parentElement || null;
    const cnfWrap = cnfInput?.closest("div.relative")?.parentElement || null;

    function applyModeState() {
      if (existing) {
        extensionEl.innerHTML = `<div class="p-3 rounded-xl bg-surface-container-low border border-outline-variant/40 text-caption text-on-surface-variant">
          Uncheck <strong>Tools Access Active</strong> to immediately block sign-ins and active sessions for this Tools user without deleting audit history.
        </div>`;
        return;
      }

      const mode = modeSelect?.value || "create";
      const isLink = mode === "link";
      [pwdWrap, cnfWrap].forEach((wrap) => {
        if (wrap) wrap.classList.toggle("hidden", isLink);
      });
      [pwdInput, cnfInput].forEach((input) => {
        if (!input) return;
        input.required = !isLink;
        input.disabled = isLink;
      });
      if (isLink) {
        clearPasswordInputs();
      }

      extensionEl.innerHTML = isLink
        ? `<div class="p-3 rounded-xl bg-secondary-fixed/40 border border-secondary/20 text-caption text-on-surface">
            <strong>Link Existing Firebase Account:</strong> Looks up the existing Firebase Authentication UID for this email on the Tools backend and creates only the Tools access profile. Its existing Firebase password is never modified.
          </div>`
        : `<div class="p-3 rounded-xl bg-primary-fixed/40 border border-primary/20 text-caption text-on-surface">
            <strong>Create New Firebase Account:</strong> Creates a new Firebase Authentication user on the Tools backend (email verification required) and binds its Firebase UID to this Tools access profile. Passwords are never saved or logged.
          </div>`;
    }

    if (modeSelect && !existing) {
      modeSelect.addEventListener("change", applyModeState);
    }
    applyModeState();

    return {
      validateBeforeSave() {
        if (!existing) {
          const mode = modeSelect?.value || "create";
          if (mode === "link") {
            return true;
          }
          const pwd = pwdInput?.value || "";
          const cnf = cnfInput?.value || "";
          if (!pwd || !cnf) {
            clearPasswordInputs();
            showToast("Initial password and confirm password are required.", "error");
            return false;
          }
          if (pwd !== cnf) {
            clearPasswordInputs();
            showToast("Initial password and confirm password do not match.", "error");
            pwdInput?.focus();
            return false;
          }
          if (pwd.length < 8 || !pwd.trim() || !/[A-Za-z]/.test(pwd) || !/\d/.test(pwd)) {
            clearPasswordInputs();
            showToast("Initial password must be at least 8 characters and include letters and numbers.", "error");
            pwdInput?.focus();
            return false;
          }
        }
        return true;
      },
      mutatePayload(payload) {
        if (!existing && (payload.provisioning_mode || "create") === "link") {
          delete payload.password;
          delete payload.confirm_password;
        }
      },
    };
  };
}

(async () => {
  const ctx = await initAdminShell({ activePageId: "tools-users", requiredModule: "tools-users" });
  if (!ctx || ctx.denied) return;
  const { user } = ctx;

  const root = document.getElementById("page-root");
  root.innerHTML = `
    <div class="space-y-space-lg">
      <div class="bg-surface-container-lowest p-4 rounded-xl shadow-sm flex flex-wrap gap-2">
        <button data-tutab="users" type="button" class="tutab px-4 py-2 rounded-lg bg-primary text-on-primary font-label-md font-semibold">Tools Users</button>
        ${user.role === "super_admin" ? `<button data-tutab="logs" type="button" class="tutab px-4 py-2 rounded-lg bg-surface-container text-on-surface font-label-md font-semibold">Tools Login &amp; Access Logs</button>` : ""}
      </div>
      <div id="tools-users-crud-root"></div>
      <section id="tools-logs-root" class="hidden bg-surface-container-lowest p-space-lg rounded-xl shadow-sm space-y-4">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 class="font-headline-sm text-headline-sm font-bold">Tools Portal Access &amp; Lockout Audit Log</h2>
            <p class="text-caption text-on-surface-variant">Recent logins, failures, lockouts, password changes, and tool openings (no passwords or tokens logged).</p>
          </div>
          <select id="toolsLogFilter" class="px-3 py-2 rounded-lg bg-surface-container-low border border-outline-variant/50 text-body-sm">
            <option value="all">All Events</option>
            <option value="login_success">Login Success</option>
            <option value="login_failed">Login Failed</option>
            <option value="login_locked">Account Locked</option>
            <option value="email_unverified">Email Unverified</option>
            <option value="login_denied">Access Denied</option>
            <option value="password_changed">Password Changed</option>
            <option value="tool_open">Tool Opened</option>
          </select>
        </div>
        <div class="overflow-x-auto">
          <table class="w-full text-left border-collapse text-body-sm">
            <thead>
              <tr class="border-b border-surface-container text-caption uppercase text-on-surface-variant">
                <th class="py-3 px-4">Time</th>
                <th class="py-3 px-4">Event</th>
                <th class="py-3 px-4">User Email</th>
                <th class="py-3 px-4">Detail</th>
                <th class="py-3 px-4">IP</th>
              </tr>
            </thead>
            <tbody id="toolsLogsTbody" class="divide-y divide-surface-container-low"></tbody>
          </table>
        </div>
      </section>
    </div>
  `;

  mountCrudModule({
    container: document.getElementById("tools-users-crud-root"),
    user,
    moduleKey: "tools-users",
    title: "Tools Portal Users",
    subtitle: "Provision Firebase Authentication accounts and control access to tools.upayservices.com.",
    endpoint: "/api/admin/tools-users/",
    hideAddButton: !canAccessModule(user, "tools-users", "add"),
    formExtension: createToolsUserFormExtension(),
    columns: [
      { label: "User ID", render: (r) => `<span class="font-mono font-semibold text-primary">${escapeHtml(r.user_code || "—")}</span>` },
      {
        label: "Tools User",
        render: (r) => `<div><div class="font-semibold">${escapeHtml(r.full_name)}</div><div class="text-caption text-on-surface-variant">${escapeHtml(r.email)}</div></div>`,
      },
      { label: "Firebase UID", render: (r) => `<span class="font-mono text-caption text-on-surface-variant">${escapeHtml(r.user_uid)}</span>` },
      { label: "Last Login", render: (r) => formatDateTime(r.last_login_at) },
      {
        label: "Status",
        render: (r) => `<span class="px-2 py-0.5 rounded-full text-caption font-semibold ${r.is_active ? "bg-secondary-fixed text-on-secondary-fixed" : "bg-error-container text-error"}">${r.is_active ? "ACTIVE" : "DISABLED"}</span>`,
      },
    ],
    fields: (existing) => [
      ...(existing
        ? [
            { key: "user_code", label: "Tools User ID", readOnly: true },
            { key: "user_uid", label: "Firebase UID", readOnly: true },
            { key: "email", label: "Email Address", type: "email", readOnly: true },
          ]
        : [
            {
              key: "provisioning_mode",
              label: "Firebase Account Setup",
              type: "select",
              default: "create",
              required: true,
              options: [
                { value: "create", label: "Create a new Firebase account" },
                { value: "link", label: "Link an existing Firebase account" },
              ],
            },
            { key: "full_name", label: "Full Name", required: true },
            { key: "email", label: "Email Address", type: "email", required: true },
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
          ]),
      ...(existing ? [{ key: "full_name", label: "Full Name", required: true }] : []),
      { key: "mobile_number", label: "Mobile Number" },
      { key: "notes", label: "Internal Notes", type: "textarea" },
      { key: "is_active", label: "Tools Access Active", type: "checkbox", default: true },
    ],
  });

  async function loadToolsLogs() {
    const ev = document.getElementById("toolsLogFilter").value;
    const tbody = document.getElementById("toolsLogsTbody");
    tbody.innerHTML = `<tr><td colspan="5" class="py-6 text-center text-on-surface-variant">Loading logs...</td></tr>`;
    try {
      const resp = await api.get(`/api/admin/tools-logs/?page_size=40&event_type=${encodeURIComponent(ev)}`);
      const rows = resp.results || [];
      tbody.innerHTML = rows.length
        ? rows
            .map(
              (r) => `
          <tr>
            <td class="py-2.5 px-4 text-caption">${formatDateTime(r.created_at)}</td>
            <td class="py-2.5 px-4 font-semibold text-caption">${escapeHtml(String(r.event_type || "").toUpperCase())}</td>
            <td class="py-2.5 px-4 font-mono text-caption">${escapeHtml(r.masked_email || "—")}</td>
            <td class="py-2.5 px-4 text-caption">${escapeHtml(r.detail || "—")}</td>
            <td class="py-2.5 px-4 font-mono text-caption">${escapeHtml(r.ip_address || "—")}</td>
          </tr>
        `
            )
            .join("")
        : `<tr><td colspan="5" class="py-6 text-center text-on-surface-variant">No log events recorded yet.</td></tr>`;
    } catch (err) {
      tbody.innerHTML = `<tr><td colspan="5" class="py-6 text-center text-error">${escapeHtml(err.message)}</td></tr>`;
    }
  }

  document.getElementById("toolsLogFilter").addEventListener("change", loadToolsLogs);
  document.querySelectorAll(".tutab").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll(".tutab").forEach((b) => {
        b.classList.remove("bg-primary", "text-on-primary");
        b.classList.add("bg-surface-container", "text-on-surface");
      });
      btn.classList.add("bg-primary", "text-on-primary");
      btn.classList.remove("bg-surface-container", "text-on-surface");

      const t = btn.dataset.tutab;
      document.getElementById("tools-users-crud-root").classList.toggle("hidden", t !== "users");
      document.getElementById("tools-logs-root").classList.toggle("hidden", t !== "logs");
      if (t === "logs") loadToolsLogs();
    });
  });
})();
