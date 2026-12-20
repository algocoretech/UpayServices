import { api, resolveMediaUrl } from "../services/api.js";
import { firebaseSignOut } from "../services/firebase.js";
import { escapeHtml, showToast, confirmDialog } from "./ui.js";

const NAV_ITEMS = [
  { group: "Main" },
  { id: "dashboard", label: "Dashboard", icon: "dashboard", href: "dashboard.html", module: "dashboard" },
  { group: "Platform Operations" },
  { id: "services", label: "Website Management", icon: "web", href: "services.html", module: "website" },
  { id: "site-settings", label: "Site, Legal & Stats", icon: "settings_applications", href: "site-settings.html", module: "website" },
  { id: "hero-faq", label: "Hero & FAQ Management", icon: "view_carousel", href: "hero-faq.html", module: "hero-faq" },
  { id: "announcements", label: "Announcement Management", icon: "campaign", href: "announcements.html", module: "announcements" },
  { id: "offers", label: "Offers Management", icon: "local_offer", href: "offers.html", module: "offers" },
  { id: "testimonials", label: "Testimonials Management", icon: "reviews", href: "testimonials.html", module: "testimonials" },
  { id: "leadership", label: "Leadership & Team", icon: "diversity_3", href: "leadership.html", module: "leadership" },
  { id: "gallery", label: "Gallery Management", icon: "photo_library", href: "gallery.html", module: "gallery" },
  { id: "branches", label: "Branch Management", icon: "store", href: "branches.html", module: "branches" },
  { id: "employees", label: "Employee Management", icon: "badge", href: "employees.html", module: "employees", superAdminOnly: true },
  { id: "interns", label: "Intern Management", icon: "school", href: "interns.html", module: "interns", superAdminOnly: true },
  { id: "customers", label: "Customer Management", icon: "group", href: "customers.html", module: "customers" },
  { id: "certificates", label: "Certificate Management", icon: "verified_user", href: "certificates.html", module: "certificates", superAdminOnly: true },
  { id: "tools", label: "Tools Portal", icon: "construction", href: "tools.html", module: "tools" },
  { group: "Governance & Controls" },
  { id: "user-roles", label: "User & Access Roles", icon: "admin_panel_settings", href: "users.html", module: "user-roles", badge: "Super Admin" },
  { id: "tools-users", label: "Tools Users", icon: "manage_accounts", href: "tools-users.html", module: "tools-users" },
  { id: "admin-control", label: "Administrative Control", icon: "tune", href: "administrative-control.html", module: "admin-control", superAdminOnly: true },
];

export const MODULE_SUPPORTED_ACTIONS = {
  dashboard: ["view"],
  website: ["view", "add", "edit", "manage"],
  "hero-faq": ["view", "add", "edit", "manage"],
  announcements: ["view", "add", "edit", "manage"],
  offers: ["view", "add", "edit", "manage"],
  testimonials: ["view", "add", "edit", "manage"],
  leadership: ["view", "add", "edit", "manage"],
  gallery: ["view", "add", "edit", "manage"],
  branches: ["view", "add", "edit", "manage"],
  employees: ["view", "add", "edit", "manage"],
  interns: ["view", "add", "edit", "manage"],
  customers: ["view", "add", "edit", "manage", "export"],
  certificates: ["view", "add", "edit", "manage"],
  tools: ["view", "add", "edit", "manage"],
  "tools-users": ["view", "add", "edit"],
  "user-roles": ["view", "add"],
  "admin-control": ["view", "manage"],
};

export const ROLE_DEFAULT_PERMISSIONS = {
  admin: {
    dashboard: ["view"],
    website: ["view", "add", "edit", "manage"],
    "hero-faq": ["view", "add", "edit", "manage"],
    announcements: ["view", "add", "edit", "manage"],
    offers: ["view", "add", "edit", "manage"],
    testimonials: ["view", "add", "edit", "manage"],
    leadership: ["view", "add", "edit", "manage"],
    gallery: ["view", "add", "edit", "manage"],
    branches: ["view", "add", "edit", "manage"],
    employees: [],
    interns: [],
    customers: ["view", "add", "edit", "manage", "export"],
    certificates: [],
    tools: ["view", "add", "edit", "manage"],
    "tools-users": ["view", "add", "edit"],
    "user-roles": ["view", "add"],
    "admin-control": [],
  },
  staff: Object.fromEntries(Object.keys(MODULE_SUPPORTED_ACTIONS).map((k) => [k, []])),
};

function normalizeAction(action) {
  const clean = String(action || "").trim().toLowerCase();
  if (clean === "create") return "add";
  if (clean === "delete") return "manage";
  return clean;
}

// Precedence rule (mirrored from public_website/admin_api/permissions.py):
// 1. Inactive -> deny all. 2. super_admin -> full access.
// 3. Explicit per-user override list in module_permissions[moduleKey] overrides role defaults.
// 4. Otherwise fall back to ROLE_DEFAULT_PERMISSIONS[user.role][moduleKey].
export function canAccessModule(user, moduleKey, action = "view") {
  if (!user || !user.is_active) return false;
  if (user.role === "super_admin") return true;
  const cleanAction = normalizeAction(action);

  if (user.effective_permissions && Array.isArray(user.effective_permissions[moduleKey])) {
    return user.effective_permissions[moduleKey].includes(cleanAction);
  }
  const overrides = user.module_permissions || {};
  if (Array.isArray(overrides[moduleKey])) {
    return overrides[moduleKey].map(normalizeAction).includes(cleanAction);
  }
  const roleDefaults = ROLE_DEFAULT_PERMISSIONS[user.role] || ROLE_DEFAULT_PERMISSIONS.staff;
  const allowed = roleDefaults[moduleKey] || [];
  return Array.isArray(allowed) && allowed.includes(cleanAction);
}

function roleLabel(role) {
  if (role === "super_admin") return "Super Admin";
  if (role === "admin") return "Admin";
  return "Staff";
}

function initialsOf(name) {
  const parts = (name || "UP").trim().split(/\s+/);
  return ((parts[0]?.[0] || "") + (parts[1]?.[0] || "")).toUpperCase() || "UP";
}

export async function initAdminShell({ activePageId, requiredModule = null }) {
  let meResp;
  try {
    meResp = await api.get("/api/admin/auth/me/");
  } catch (err) {
    if (err.status === 401 || err.status === 403) {
      window.location.href = "login.html?reason=unauthorized";
    }
    throw err;
  }

  const user = meResp.user;
  if (!user || !user.is_active) {
    window.location.href = "login.html?reason=inactive";
    return null;
  }

  const sidebar = document.getElementById("admin-sidebar");
  const header = document.getElementById("admin-header");

  if (sidebar) {
    const navHtml = NAV_ITEMS.map((item) => {
      if (item.group) {
        return `<div class="px-3 pb-1 pt-4 first:pt-2 text-caption uppercase tracking-wider text-primary-fixed-dim/80 font-semibold">${escapeHtml(item.group)}</div>`;
      }
      if (!canAccessModule(user, item.module, "view")) {
        return "";
      }
      const isActive = item.id === activePageId;
      const cls = isActive
        ? "flex items-center justify-between gap-3 px-3 py-2 bg-primary-container text-on-primary font-semibold shadow-sm rounded-lg text-label-md"
        : "flex items-center justify-between gap-3 px-3 py-2 text-primary-fixed hover:bg-primary-container/50 hover:text-on-primary transition-colors rounded-lg text-label-md";
      const badgeHtml = item.badge
        ? `<span class="px-1.5 py-0.5 rounded text-caption uppercase tracking-wider font-semibold bg-tertiary-container text-on-primary">${escapeHtml(item.badge)}</span>`
        : "";
      return `
        <a ${isActive ? 'aria-current="page"' : ""} class="${cls}" href="${item.href}">
          <span class="flex items-center gap-3 min-w-0">
            <span class="material-symbols-outlined text-xl shrink-0">${item.icon}</span>
            <span class="truncate">${escapeHtml(item.label)}</span>
          </span>
          ${badgeHtml}
        </a>
      `;
    }).join("");

    sidebar.innerHTML = `
      <div class="h-16 flex items-center justify-between px-6 bg-primary-container/40 shrink-0">
        <a href="dashboard.html" class="flex items-center gap-3">
          <div class="w-9 h-9 rounded-lg bg-surface-container-lowest flex items-center justify-center p-1 shadow-sm flex-shrink-0">
            <img src="assets/logo_light_icon.svg" alt="UPAY" class="w-full h-full object-contain" onerror="this.style.display='none'">
          </div>
          <div class="flex flex-col">
            <span class="text-title-md font-bold tracking-tight text-on-primary leading-tight">UPAY SERVICES</span>
            <span class="text-caption text-primary-fixed-dim uppercase tracking-wider font-semibold">Admin Portal</span>
          </div>
        </a>
        <button id="sidebar-close-btn" type="button" class="lg:hidden p-1.5 rounded-lg text-primary-fixed hover:bg-primary-container/50">
          <span class="material-symbols-outlined">close</span>
        </button>
      </div>
      <div class="flex-1 overflow-y-auto px-space-sm py-space-md">
        <nav class="space-y-space-xs">${navHtml}</nav>
      </div>
      <div class="p-space-sm bg-primary-container/30 shrink-0">
        <div class="flex items-center justify-between px-3 py-2 text-primary-fixed-dim text-caption">
          <span>Role: ${escapeHtml(roleLabel(user.role))}</span>
          <span class="inline-flex items-center px-1.5 py-0.5 rounded text-caption text-on-secondary font-semibold bg-secondary">ACTIVE</span>
        </div>
      </div>
    `;
  }

  if (header) {
    const avatarHtml = user.photo_url
      ? `<img alt="Profile" class="w-8 h-8 rounded-full object-cover ring-2 ring-primary/20" src="${escapeHtml(resolveMediaUrl(user.photo_url))}">`
      : `<div class="w-8 h-8 rounded-full bg-primary text-on-primary flex items-center justify-center text-xs font-bold ring-2 ring-primary/20">${escapeHtml(initialsOf(user.full_name))}</div>`;

    header.innerHTML = `
      <div class="flex items-center gap-3 min-w-0">
        <button id="sidebar-open-btn" type="button" class="lg:hidden p-2 rounded-lg text-on-surface-variant hover:bg-surface-container-high" aria-label="Open menu">
          <span class="material-symbols-outlined">menu</span>
        </button>
        <div class="relative w-64 sm:w-80 hidden sm:block">
          <span class="material-symbols-outlined absolute left-3 top-1/2 -translate-y-1/2 text-outline text-lg">search</span>
          <input id="global-search-input" class="w-full pl-9 pr-4 py-1.5 bg-surface-container-low text-on-surface font-body-sm text-body-sm rounded-lg focus:outline-none focus:bg-surface-container-lowest focus:ring-2 focus:ring-primary/20 placeholder:text-outline transition-all" placeholder="Quick search on current view..." type="text">
        </div>
      </div>
      <div class="flex items-center gap-space-md">
        <div class="hidden md:flex items-center gap-2 px-2.5 py-1 rounded bg-secondary-fixed/30 text-on-secondary-container font-label-sm text-label-sm">
          <span class="w-2 h-2 rounded-full bg-secondary"></span>
          <span>Trusted Session</span>
        </div>
        <div class="h-6 w-px bg-outline-variant/60 hidden md:block"></div>
        <div class="flex items-center gap-3 pl-1">
          <div class="flex-col text-right hidden sm:flex">
            <span class="font-label-md text-label-md text-on-surface font-semibold leading-tight">${escapeHtml(user.full_name || roleLabel(user.role))}</span>
            <span class="font-caption text-caption text-on-surface-variant leading-none">${escapeHtml(user.email)}</span>
          </div>
          <div class="relative group">
            <button id="profile-menu-btn" class="flex items-center gap-1.5 focus:outline-none" type="button">
              ${avatarHtml}
              <span class="material-symbols-outlined text-on-surface-variant text-lg group-hover:text-on-surface transition-colors">expand_more</span>
            </button>
            <div id="profile-menu-dropdown" class="absolute right-0 mt-2 w-56 bg-surface-container-lowest rounded-xl shadow-[0_4px_16px_rgba(0,0,0,0.08)] border border-outline-variant/30 py-1.5 opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all duration-150 z-50">
              <div class="px-4 py-2 border-b border-surface-container-low">
                <p class="font-label-md text-label-md font-semibold text-on-surface truncate">${escapeHtml(user.full_name)}</p>
                <p class="font-caption text-caption text-on-surface-variant truncate">${escapeHtml(roleLabel(user.role))} • ${escapeHtml(user.user_code || "")}</p>
              </div>
              <a class="flex items-center gap-2 px-4 py-2 font-label-md text-label-md text-on-surface-variant hover:text-on-surface hover:bg-surface-container-low" href="profile.html">
                <span class="material-symbols-outlined text-base">manage_accounts</span>Profile &amp; Devices
              </a>
              ${user.role === "super_admin" ? `
              <a class="flex items-center gap-2 px-4 py-2 font-label-md text-label-md text-on-surface-variant hover:text-on-surface hover:bg-surface-container-low" href="administrative-control.html">
                <span class="material-symbols-outlined text-base">security</span>Security Audit
              </a>` : ""}
              <div class="h-px bg-surface-container-high my-1"></div>
              <button id="logout-btn" type="button" class="w-full text-left flex items-center gap-2 px-4 py-2 font-label-md text-label-md text-error hover:bg-error-container/30">
                <span class="material-symbols-outlined text-base">logout</span>Sign Out
              </button>
              <button id="logout-untrust-btn" type="button" class="w-full text-left flex items-center gap-2 px-4 py-2 font-label-sm text-label-sm text-error/80 hover:bg-error-container/30">
                <span class="material-symbols-outlined text-base">devices_off</span>Sign Out &amp; Untrust Device
              </button>
            </div>
          </div>
        </div>
      </div>
    `;
  }

  // Mobile drawer handlers
  const openBtn = document.getElementById("sidebar-open-btn");
  const closeBtn = document.getElementById("sidebar-close-btn");
  let backdrop = document.getElementById("sidebar-backdrop");
  if (!backdrop) {
    backdrop = document.createElement("div");
    backdrop.id = "sidebar-backdrop";
    backdrop.className = "fixed inset-0 bg-black/40 z-40 hidden lg:hidden";
    document.body.appendChild(backdrop);
  }
  const closeDrawer = () => {
    sidebar?.classList.remove("open");
    backdrop.classList.add("hidden");
  };
  openBtn?.addEventListener("click", () => {
    sidebar?.classList.add("open");
    backdrop.classList.remove("hidden");
  });
  closeBtn?.addEventListener("click", closeDrawer);
  backdrop.addEventListener("click", closeDrawer);

  // Logout handlers
  const handleLogout = async (revokeDevice) => {
    if (revokeDevice) {
      const ok = await confirmDialog({
        title: "Sign Out & Remove Device Trust",
        message: "You will sign out and this browser will require email verification on the next login.",
        confirmLabel: "Sign Out & Untrust",
        danger: true,
      });
      if (!ok) return;
    }
    try {
      await api.post("/api/admin/auth/logout/", { revoke_device: revokeDevice }, { skipAuthRedirect: true });
    } catch (_) {
      // Proceed with client signout even if session already expired
    }
    await firebaseSignOut();
    window.location.href = "login.html?logged_out=1";
  };

  document.getElementById("logout-btn")?.addEventListener("click", () => handleLogout(false));
  document.getElementById("logout-untrust-btn")?.addEventListener("click", () => handleLogout(true));

  if (requiredModule && !canAccessModule(user, requiredModule, "view")) {
    const main = document.querySelector("main");
    if (main) {
      main.innerHTML = `
        <div class="max-w-xl mx-auto mt-16 bg-surface-container-lowest rounded-xl p-8 shadow-sm text-center">
          <div class="w-14 h-14 rounded-full bg-error-container text-error flex items-center justify-center mx-auto mb-4">
            <span class="material-symbols-outlined text-3xl">gpp_maybe</span>
          </div>
          <h1 class="font-headline-md text-headline-md font-bold text-on-surface">Access Restricted</h1>
          <p class="font-body-md text-body-md text-on-surface-variant mt-2">
            Your role (${escapeHtml(roleLabel(user.role))}) does not have permission to access this module.
          </p>
          <a href="dashboard.html" class="inline-flex items-center gap-2 mt-6 px-5 py-2.5 bg-primary text-on-primary rounded-lg font-label-md font-semibold">
            <span class="material-symbols-outlined text-base">arrow_back</span>Return to Dashboard
          </a>
        </div>
      `;
    }
    showToast("Access denied for this module.", "error");
    return { user, denied: true };
  }

  return { user, denied: false };
}
