# UPAY SERVICES — REST API Documentation

**Framework:** Django `6.1.4` + Django REST Framework `3.18.3`  
**Standard Error Format:** `{"ok": false, "status_code": <code>, "detail": ...}` (via `website/exceptions.py`)

---

## 1. Public Website APIs (`12` Endpoints, `AllowAny`)

- `GET /api/site-config/` — Active `SiteConfig`.
- `GET /api/home/` — Active homepage slides, categories, featured services, notices, offers, consented testimonials, and FAQs.
- `GET /api/about/` — Consented team, public-approved registrations, verified stats, and active gallery.
- `GET /api/services/?category=<slug>&q=<query>` — Active categories and filtered services.
- `GET /api/branches/` — Active branches and Contact FAQs.
- `GET /api/certificates/verify/?number=<cert_no>` — Public certificate verification (`tracking` throttle `30/min`; enforces `category` in `intern`/`employee`/`experience` and `is_public_verifiable=True`).
- `GET /api/certificates/preview/?number=<cert_no>` — On-demand dynamic `image/svg+xml` preview (`tracking` throttle `30/min`; requires `is_public_verifiable=True`, `category` in `intern`/`employee`/`experience`, and `status='valid'` — returns `403` if revoked and `404` if missing/private). Renders from `website/certificate_template.py` without saving to disk, DB, `media/`, or Cloudinary, with `Cache-Control: no-store, private` and `Content-Security-Policy: default-src 'none'`. Exposes only certificate display fields (`certificate_number`, `recipient_name`, `certificate_type`, `category`, `role_or_designation`, `department`, `start_date`/`completion_date`, `issuing_organization`, `issue_date`, `remarks`). PNG, JPEG, and PDF downloads are generated client-side in the browser.
- `GET /api/captcha/` — One-time SVG CAPTCHA (`5 min` TTL).
- `POST /api/inquiries/` — Inquiry submission (`10/hour` throttle).
- `POST /api/tracking/init/`, `POST /api/tracking/verify/`, `GET /api/tracking/status/`, `POST /api/tracking/reset/` — Application tracking Flow A/B (with `30-min` / `24-hr` lockout and read-only `tracking` DB fallback).

---

## 2. Admin Panel Authentication & Session APIs (`/api/admin/auth/*`)

All unsafe HTTP methods require `X-CSRFToken` and `credentials: 'include'`.

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| `GET` | `/api/admin/auth/csrf/` | `AllowAny` | Sets & returns `csrfToken`. |
| `POST` | `/api/admin/auth/login/` | `AllowAny` (`10/min`) | Verifies Firebase ID token, checks `email_verified`, `AdminUserProfile.is_active`, and 7-day `upay_trusted_device` cookie. Issues Django session if trusted, or sends 10-min single-use Resend link + sets `upay_pending_challenge` HttpOnly cookie. |
| `GET` | `/api/admin/auth/verification-status/` | `AllowAny` | Checks pending status using `upay_pending_challenge` HttpOnly cookie (`pending` / `verified` / `expired` / `completed`). |
| `POST` | `/api/admin/auth/resend-verification/` | `AllowAny` (`5/min`) | Enforces 60-sec cooldown and sends fresh single-use Resend link. |
| `POST` | `/api/admin/auth/verify-link/` | `AllowAny` | Validates single-use token (`token_hash`). Issues session + trusted-device cookie **only** if `upay_pending_challenge` matches initiating browser; otherwise returns `verified_other_browser` without issuing session. |
| `POST` | `/api/admin/auth/complete-login/` | `AllowAny` | Completes session & device trust on the initiating browser after cross-browser link verification. |
| `POST` | `/api/admin/auth/logout/` | Session | Ends `LoginSession` & Django session; retains trusted-device cookie unless `{"revoke_device": true}` is sent. |
| `POST` | `/api/admin/auth/password-reset-ack/` | `AllowAny` | Revokes active `TrustedDevice` and `LoginSession` rows after Firebase password reset. |
| `GET/PATCH` | `/api/admin/auth/me/` | `IsAuthenticatedAdmin` | Returns/updates own profile + active `TrustedDevice` list. |
| `POST` | `/api/admin/auth/devices/<id>/revoke/` | `IsAuthenticatedAdmin` | Revokes a specific `TrustedDevice` and associated sessions. |

---

## 3. Admin Panel Operational & Governance APIs (`/api/admin/*`)

All routes below enforce `AdminSessionAuthentication` + `ModuleRBACPermission` or `SuperAdminOnly`.

- **Dashboard & Uploads:**
  - `GET /api/admin/dashboard/summary/?timeframe=today|7d|30d|month|all`
  - `POST /api/admin/uploads/` (`multipart/form-data`; enforces module RBAC + `profile` isolation; validates `.png/.jpg/.jpeg/.webp` only via Pillow, 5 MB max, dimensions `1..8000` px; signed upload to Cloudinary `upay-services/production/<module>/...`, `type='authenticated'` for `employees`/`interns`/`admin_users`/`profile`).
- **Site, Content & Inquiry CRUDs:**
  - `GET/PATCH /api/admin/site-config/`
  - `GET/POST /api/admin/categories/`, `PATCH/DELETE /api/admin/categories/<id>/`, `POST /api/admin/categories/reorder/`
  - `GET/POST /api/admin/services/`, `PATCH/DELETE /api/admin/services/<id>/`, `PATCH /api/admin/services/<id>/toggle-featured/`
  - `GET/POST /api/admin/hero-slides/`, `PATCH/DELETE /api/admin/hero-slides/<id>/`
  - `GET/POST /api/admin/faqs/`, `PATCH/DELETE /api/admin/faqs/<id>/`
  - `GET/POST /api/admin/notices/`, `PATCH/DELETE /api/admin/notices/<id>/`
  - `GET/POST /api/admin/offers/`, `PATCH/DELETE /api/admin/offers/<id>/`
  - `GET/POST /api/admin/testimonials/`, `PATCH/DELETE /api/admin/testimonials/<id>/`
  - `GET/POST /api/admin/team/`, `PATCH/DELETE /api/admin/team/<id>/`
  - `GET/POST /api/admin/gallery/`, `PATCH/DELETE /api/admin/gallery/<id>/`
  - `GET/POST /api/admin/branches/`, `PATCH/DELETE /api/admin/branches/<id>/`
  - `GET/POST /api/admin/legal-policies/`, `PATCH /api/admin/legal-policies/<id>/`, `POST /api/admin/legal-policies/<id>/approve/` (`SuperAdminOnly`)
  - `GET/POST /api/admin/registrations/`, `PATCH/DELETE /api/admin/registrations/<id>/`
  - `GET/POST /api/admin/stats/`, `PATCH/DELETE /api/admin/stats/<id>/`
  - `GET/POST /api/admin/seo/`, `PATCH/DELETE /api/admin/seo/<id>/`
  - `GET/POST /api/admin/inquiries/`, `PATCH/DELETE /api/admin/inquiries/<id>/`, `GET /api/admin/inquiries/export/`
  - *(Note: Non-Super Admin `DELETE` requests on content/inquiry routes return `202 Accepted` and create an `ApprovalRequest`.)*
- **Super Admin Protected Modules (`SuperAdminOnly`):**
  - `GET/POST /api/admin/employees/`, `PATCH/DELETE /api/admin/employees/<id>/`
  - `GET/POST /api/admin/interns/`, `PATCH/DELETE /api/admin/interns/<id>/`
  - `GET/POST /api/admin/certificates/`, `PATCH/DELETE /api/admin/certificates/<id>/`, `GET /api/admin/certificates/<id>/preview/` (Super Admin on-demand SVG preview)
  - `GET/POST /api/admin/users/`, `PATCH /api/admin/users/<id>/`
  - `GET/POST /api/admin/permission-requests/`, `POST /api/admin/permission-requests/<id>/<approve|reject>/`
  - `GET /api/admin/approvals/`, `POST /api/admin/approvals/<id>/<approve|reject>/`
  - `GET /api/admin/audit-logs/`
  - `GET /api/admin/tracking/applications/` (read-only `SELECT` on external `tracking` DB)
  - `GET/POST /api/admin/tracking/lockouts/` (view/reset `TrackingAttemptState` & view `TrackingAccessLog`)
