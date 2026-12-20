# UPAY SERVICES — Admin Panel Integration Guide

## 1. Architecture Overview

- **`admin_panel/app/`** serves the refactored Stitch-aligned Admin Panel HTML/CSS/ES-Module frontend (`noindex, nofollow` on all pages).
- **`public_website/`** remains the sole Django + DRF backend and sole owner of MySQL migrations on `upay_public_db`.
- Admin Panel JavaScript communicates strictly over HTTPS/REST with `credentials: 'include'` and `X-CSRFToken` headers—never connecting directly to MySQL.

---

## 2. Authentication & 7-Day Trusted Device Flow

1. **Firebase Client Auth:** User signs in via Firebase Email + Password (`js/services/firebase.js`). Unverified Firebase emails are blocked (`403`) with a resend option.
2. **Backend Token Verification:** `POST /api/admin/auth/login/` verifies the Firebase ID token server-side (`firebase-admin` with `check_revoked=True`) and checks `AdminUserProfile` (`is_active=True`).
3. **Trusted Device Check:**
   - If the `upay_trusted_device` HttpOnly cookie matches an active `TrustedDevice` whose `last_verified_at` is within `DEVICE_TRUST_DAYS` (`7` days) and `expires_at > now()`, Django issues an authenticated session (`LoginSession` + `django_session`) immediately.
   - On first login, new device/browser, or after 7 days: Django generates a 10-minute single-use token (stored as SHA-256 `token_hash` in `LoginVerification`), sets an HttpOnly `upay_pending_challenge` cookie bound to the initiating browser, and emails the link via **Resend**.
4. **Cross-Browser Link Protection:**
   - Opening the link in the initiating browser consumes the single-use token, registers `TrustedDevice`, and grants the Django session.
   - Opening the link in a different browser marks the challenge verified without issuing a session or device cookie to that second browser; the initiating browser completes login via `POST /api/admin/auth/complete-login/`.
5. **Logout & Password Reset:**
   - Normal logout ends the Django session while retaining `upay_trusted_device`.
   - "Sign Out & Untrust Device" or specific device revocation deactivates that `TrustedDevice` and clears its cookie.
   - Password reset revokes active `TrustedDevice` and `LoginSession` records.

---

## 3. Frontend Build & Run Notes

1. Configure `admin_panel/.env` (public Firebase Web Config + `ADMIN_API_BASE_URL`).
2. Generate runtime config: `python3 admin_panel/scripts/build_config.py` (writes gitignored `admin_panel/app/config/runtime-config.js`).
3. Serve `admin_panel/app/` via any static server matching `CORS_ALLOWED_ORIGINS` (e.g. `python3 -m http.server 5500 --directory admin_panel/app`).
4. Ensure `public_website/.env` has `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` matching the Admin Panel origin.
