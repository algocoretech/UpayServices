# UPAY SERVICES — Backend & Admin Panel Technical Audit

**Updated:** 08 December 2026  
**Environment:** Django `6.1.4` + DRF `3.18.3` + MySQL (`default`: `upay_public_db`, `tracking`: `upayssmk_upay_trackingDB` read-only) + Firebase Admin SDK `7.8.0` + Resend `2.57.0` + `django-cors-headers` `4.9.0`

---

## 1. Final Workspace Structure

```text
upayservices/
├── .gitignore                           # Excludes .env, .env.*, *-firebase-adminsdk-*.json, runtime-config.js
├── admin_panel/
│   ├── .env                             # Gitignored non-secret public Firebase Web Config & ADMIN_API_BASE_URL
│   ├── .env.example                     # Placeholder frontend env template
│   ├── .gitignore
│   ├── package.json
│   ├── scripts/build_config.py          # Generates gitignored app/config/runtime-config.js from .env
│   ├── app/                             # Refactored production Admin Panel SPA/multi-page frontend
│   │   ├── index.html, login.html, forgot-password.html, reset-password.html, verify-device.html
│   │   ├── dashboard.html, profile.html, services.html, site-settings.html
│   │   ├── hero-faq.html, announcements.html, offers.html, testimonials.html
│   │   ├── leadership.html, gallery.html, branches.html, employees.html, interns.html
│   │   ├── customers.html, certificates.html, users.html, administrative-control.html
│   │   ├── assets/                      # Official UPAY SERVICES SVGs & favicons
│   │   ├── css/admin.css
│   │   └── js/                          # tailwind-config.js, config.js, services/, components/, pages/
│   └── ui/                              # Original Google Stitch HTML reference export
├── *.md                                 # Root architecture, ERD, schema, API, deployment, and audit docs
└── public_website/                      # Public Website & Admin Backend API (owns public/admin migrations)
    ├── .env / .env.example / .gitignore / requirements.txt
    ├── config/                          # settings.py, urls.py (adds /api/admin/)
    ├── website/                         # Public site + 17 content models (migrations 0001 + 0002)
    ├── tracking/                        # TrackingAttemptState, TrackingAccessLog, readonly_mysql, db_router.py
    └── admin_api/                       # Admin auth, trusted devices, RBAC, audit logs, HR & CRUD APIs
```

---

## 2. Environment Variables Reference (No Secrets Exposed)

### Backend (`public_website/.env`)
- **Core:** `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`
- **Default DB (`upay_public_db`):** `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`
- **External Read-Only Tracking DB (`tracking` alias):** `TRACKING_DB_ENGINE`, `TRACKING_DB_HOST`, `TRACKING_DB_PORT`, `TRACKING_DB_NAME`, `TRACKING_DB_USER`, `TRACKING_DB_PASSWORD`, `TRACKING_DB_CONNECT_TIMEOUT`
- **Firebase & Resend:** `FIREBASE_SERVICE_ACCOUNT_PATH`, `RESEND_API_KEY`, `RESEND_FROM_EMAIL`
- **Device Trust & Sessions:** `DEVICE_VERIFICATION_EXPIRY_MINUTES`, `DEVICE_TRUST_DAYS`, `ADMIN_SESSION_AGE_SECONDS`
- **CORS / CSRF:** `ADMIN_PANEL_BASE_URL`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`

### Frontend (`admin_panel/.env` — Public Non-Secret Values Only)
- `ADMIN_API_BASE_URL`, `PUBLIC_WEBSITE_URL`, `FIREBASE_API_KEY`, `FIREBASE_AUTH_DOMAIN`, `FIREBASE_PROJECT_ID`, `FIREBASE_STORAGE_BUCKET`, `FIREBASE_MESSAGING_SENDER_ID`, `FIREBASE_APP_ID`, `FIREBASE_MEASUREMENT_ID`

---

## 3. Verification Summary

- `manage.py makemigrations --check --dry-run`: **No changes detected**.
- `manage.py test website tracking admin_api -v 2`: **17/17 tests passed** against MySQL `test_upay_public_db` (covering Public Website, Tracking Flow A/B & lockouts, Firebase + Resend trusted-device 7-day & 10-min verification, cross-browser challenge isolation, RBAC boundaries, approval workflows, file upload validation, and read-only external tracking DB router/failure handling).
- Frontend validation: All `22` HTML pages include `<meta name="robots" content="noindex, nofollow">` with zero broken local references, and all JS ES modules passed `node --check`.
