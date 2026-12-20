from rest_framework.permissions import BasePermission


PROTECTED_SUPER_ADMIN_MODULES = {'employees', 'interns', 'certificates', 'admin-control'}

# Supported actions per module key across the Admin Panel & backend APIs.
MODULE_SUPPORTED_ACTIONS = {
    'dashboard': ('view',),
    'website': ('view', 'add', 'edit', 'manage'),
    'hero-faq': ('view', 'add', 'edit', 'manage'),
    'announcements': ('view', 'add', 'edit', 'manage'),
    'offers': ('view', 'add', 'edit', 'manage'),
    'testimonials': ('view', 'add', 'edit', 'manage'),
    'leadership': ('view', 'add', 'edit', 'manage'),
    'gallery': ('view', 'add', 'edit', 'manage'),
    'branches': ('view', 'add', 'edit', 'manage'),
    'employees': ('view', 'add', 'edit', 'manage'),
    'interns': ('view', 'add', 'edit', 'manage'),
    'customers': ('view', 'add', 'edit', 'manage', 'export'),
    'certificates': ('view', 'add', 'edit', 'manage'),
    'tools': ('view', 'add', 'edit', 'manage'),
    'tools-users': ('view', 'add', 'edit'),
    'user-roles': ('view', 'add'),
    'admin-control': ('view', 'manage'),
}

ACTION_ALIASES = {
    'create': 'add',
    'delete': 'manage',
}

# Baseline role defaults.
# Precedence rule (applied identically on backend & frontend):
#   1. Inactive/missing profile -> deny all.
#   2. role == 'super_admin' -> allow all modules and all actions.
#   3. For 'admin' and 'staff', if `module_key` is explicitly present in
#      `profile.module_permissions` with a list value (including `[]`), that per-user
#      override list takes precedence over ROLE_DEFAULT_PERMISSIONS for that module.
#   4. Otherwise fall back to ROLE_DEFAULT_PERMISSIONS[profile.role][module_key].
ROLE_DEFAULT_PERMISSIONS = {
    'admin': {
        'dashboard': ['view'],
        'website': ['view', 'add', 'edit', 'manage'],
        'hero-faq': ['view', 'add', 'edit', 'manage'],
        'announcements': ['view', 'add', 'edit', 'manage'],
        'offers': ['view', 'add', 'edit', 'manage'],
        'testimonials': ['view', 'add', 'edit', 'manage'],
        'leadership': ['view', 'add', 'edit', 'manage'],
        'gallery': ['view', 'add', 'edit', 'manage'],
        'branches': ['view', 'add', 'edit', 'manage'],
        'employees': [],
        'interns': [],
        'customers': ['view', 'add', 'edit', 'manage', 'export'],
        'certificates': [],
        'tools': ['view', 'add', 'edit', 'manage'],
        'tools-users': ['view', 'add', 'edit'],
        'user-roles': ['view', 'add'],
        'admin-control': [],
    },
    'staff': {k: [] for k in MODULE_SUPPORTED_ACTIONS},
}

# Authoritative server-side mapping from upload folder to (module_key, allowed_actions).
# None module_key indicates an authenticated user's own self-profile upload only.
UPLOAD_FOLDER_POLICY = {
    'services': ('website', ('add', 'edit')),
    'registrations': ('website', ('add', 'edit')),
    'hero': ('hero-faq', ('add', 'edit')),
    'offers': ('offers', ('add', 'edit')),
    'testimonials': ('testimonials', ('add', 'edit')),
    'team': ('leadership', ('add', 'edit')),
    'gallery': ('gallery', ('add', 'edit')),
    'branches': ('branches', ('add', 'edit')),
    'employees': ('employees', ('add', 'edit')),
    'interns': ('interns', ('add', 'edit')),
    'admin_users': ('user-roles', ('add', 'edit')),
    'profile': (None, ()),
}


def normalize_action(action: str) -> str:
    clean = str(action or '').strip().lower()
    return ACTION_ALIASES.get(clean, clean)


def sanitize_module_permissions(raw_perms) -> dict:
    """
    Validate and normalize per-user `module_permissions` JSON without altering valid keys.
    Preserves explicit empty lists `[]` so Super Admin can revoke a role-default module.
    """
    if not isinstance(raw_perms, dict):
        return {}
    cleaned = {}
    for mod_key, raw_actions in raw_perms.items():
        if mod_key not in MODULE_SUPPORTED_ACTIONS or not isinstance(raw_actions, list):
            continue
        supported = MODULE_SUPPORTED_ACTIONS[mod_key]
        seen = []
        for raw_act in raw_actions:
            act = normalize_action(raw_act)
            if act in supported and act not in seen:
                seen.append(act)
        cleaned[mod_key] = [a for a in supported if a in seen]
    return cleaned


def get_effective_permissions(profile) -> dict:
    """Resolve full effective permissions map for every module applying precedence rules."""
    if not profile or not profile.is_active:
        return {k: [] for k in MODULE_SUPPORTED_ACTIONS}
    if profile.role == 'super_admin':
        return {k: list(acts) for k, acts in MODULE_SUPPORTED_ACTIONS.items()}

    defaults = ROLE_DEFAULT_PERMISSIONS.get(profile.role, ROLE_DEFAULT_PERMISSIONS['staff'])
    overrides = profile.module_permissions if isinstance(profile.module_permissions, dict) else {}
    effective = {}
    for mod_key, supported in MODULE_SUPPORTED_ACTIONS.items():
        if mod_key in overrides and isinstance(overrides[mod_key], list):
            raw_list = [normalize_action(a) for a in overrides[mod_key]]
            effective[mod_key] = [a for a in supported if a in raw_list]
        else:
            effective[mod_key] = list(defaults.get(mod_key, []))
    return effective


def summarize_permission_changes(before_effective: dict, after_effective: dict) -> list[str]:
    """Return human-readable, credential-free summary of granted/revoked permissions per module."""
    changes = []
    for mod_key in MODULE_SUPPORTED_ACTIONS:
        old_set = set(before_effective.get(mod_key, []))
        new_set = set(after_effective.get(mod_key, []))
        if old_set == new_set:
            continue
        added = sorted(new_set - old_set)
        removed = sorted(old_set - new_set)
        parts = []
        if added:
            parts.append(f"+[{','.join(added)}]")
        if removed:
            parts.append(f"-[{','.join(removed)}]")
        changes.append(f"{mod_key}:{' '.join(parts)}")
    return changes


def can_upload_to_folder(profile, folder: str) -> bool:
    if not profile or not profile.is_active:
        return False
    policy = UPLOAD_FOLDER_POLICY.get(folder)
    if policy is None:
        return False
    module_key, allowed_actions = policy
    if module_key is None:
        # Self-profile photo upload is allowed for any active authenticated admin/staff user
        return True
    return any(has_module_permission(profile, module_key, act) for act in allowed_actions)


def has_module_permission(profile, module_key: str, action: str) -> bool:
    if not profile or not profile.is_active:
        return False
    if profile.role == 'super_admin':
        return True
    clean_action = normalize_action(action)
    overrides = profile.module_permissions if isinstance(profile.module_permissions, dict) else {}
    if module_key in overrides and isinstance(overrides[module_key], list):
        allowed = [normalize_action(a) for a in overrides[module_key]]
        return clean_action in allowed
    defaults = ROLE_DEFAULT_PERMISSIONS.get(profile.role, ROLE_DEFAULT_PERMISSIONS['staff'])
    return clean_action in defaults.get(module_key, [])


class IsAuthenticatedAdmin(BasePermission):
    def has_permission(self, request, view):
        profile = getattr(request, 'admin_profile', None)
        return bool(profile and profile.is_active)


class SuperAdminOnly(BasePermission):
    def has_permission(self, request, view):
        profile = getattr(request, 'admin_profile', None)
        return bool(profile and profile.is_active and profile.role == 'super_admin')


class ModuleRBACPermission(BasePermission):
    """
    Views declare `module_key = '<module>'` and optional `action_map`.
    """

    METHOD_TO_ACTION = {
        'GET': 'view',
        'HEAD': 'view',
        'OPTIONS': 'view',
        'POST': 'add',
        'PUT': 'edit',
        'PATCH': 'edit',
        'DELETE': 'manage',
    }

    def has_permission(self, request, view):
        profile = getattr(request, 'admin_profile', None)
        if not profile or not profile.is_active:
            return False
        module_key = getattr(view, 'module_key', None)
        if not module_key:
            return True
        action_map = getattr(view, 'action_map', None) or self.METHOD_TO_ACTION
        action = action_map.get(request.method, 'manage')
        return has_module_permission(profile, module_key, action)
