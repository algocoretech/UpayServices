# UPAY SERVICES — Admin Panel UI Inspection & Backend Integration Assessment

**Assessment Date:** 05 December 2026  
**Scope:** Inspection and architectural assessment only (no code changes, no database/migration changes, no UI redesign, no BigRock tracking integration, no secrets exposed).  
**Workspace Layout:**
- `public_website/` — Existing Django `6.1.4` + DRF + MySQL `9.6.0` (`PyMySQL`) Public Website and shared backend (sole owner of MySQL migrations).
- `admin_panel/ui/` — Existing Google Stitch HTML5/Tailwind Admin Panel UI export (`21` screens + `design_system.md` + brand reference assets).
- Root `*.md` — Technical documentation (`DATABASE_ERD.md`, `ADMIN_PANEL_BACKEND_AUDIT.md`, `ADMIN_PANEL_MODULE_MAPPING.md`).

---

## 1. Existing UI Inspection Report

### 1.1 Framework, Technologies & Architecture
- **Format:** Static HTML5 multi-page export generated from Google Stitch (`stitch_admin_panel_upay_services.zip`, unpacked into `admin_panel/ui/`), totaling `21` screens (`19,828` lines across `*/code.html`).
- **Styling & Design System:**
  - Tailwind CSS via CDN (`https://cdn.tailwindcss.com` / `https://cdn.tailwindcss.com?plugins=forms,container-queries`) with inline `<script id="tailwind-config">` token blocks.
  - Design tokens documented in `admin_panel/ui/design_system.md` (*Financial Services Modern Core*: Primary `#014b96` / `#00356d`, Secondary `#006e20`, Surface `#faf8ff`, Inter font, 8px spacing grid).
  - Google Fonts: `Inter` and `Material Symbols Outlined`.
- **Client-Side Interactivity:**
  - Each management screen has an inline `<script>` block implementing client-side demo state (mock arrays, search/filter, pagination, modal open/close, live-preview toggles, and a top-bar role switcher `SA` / `Super Admin` / `Admin` / `Staff` to demonstrate RBAC views).
  - **API & Auth Integration Status:** `0` screens currently call `fetch()`, `axios`, `XMLHttpRequest`, or any Firebase SDK. There is no shared API service layer, router, or environment configuration file yet.
- **Assets & Media:**
  - Brand reference images (`upay_services_brand_color_system_page_0001.jpg`–`0007.jpg`, `group_13_1.png/screen.png`).
  - Some screens (e.g., `upay_services_admin_panel_login_sign_in/code.html`) reference an external `lh3.googleusercontent.com` logo URL; during integration, this should be pointed to the local official SVG assets in `public_website/static/branding/` (`logo_light.svg`, `logo_dark.svg`, etc.) or served via static assets.
- **SEO / Privacy Directives:**
  - None of the exported `code.html` files currently include `<meta name="robots" content="noindex, nofollow">`. This must be added to the Admin Panel HTML shell as an additional precaution (never as a substitute for server-side auth/RBAC).

---

## 2. List of All Available Screens (`admin_panel/ui/`)

All 21 exported screens are located under `admin_panel/ui/<screen_folder>/code.html`:

| # | Screen Folder (`admin_panel/ui/...`) | Screen Title / Purpose | Key UI Components Inspected |
|---|---|---|---|
| 1 | `upay_services_admin_panel_login_sign_in` | Admin Panel Login / Sign In | Split brand + form layout, Email + Password inputs, password visibility toggle, "Forgot Password?" link, Login button. *(Note: No Google Sign-In button in exported HTML.)* |
| 2 | `upay_services_admin_email_otp_auth_states` | Email OTP Verification States | 6-digit OTP form, state switcher buttons (Default, Success, Incorrect OTP, Expired OTP, Resend Confirmation, Too Many Attempts), Verify & Resend CTAs. |
| 3 | `upay_services_forgot_password` | Forgot Password | Email input, "Send Reset Link" button. |
| 4 | `upay_services_create_a_new_password` | Create a New Password | New/Confirm password inputs, Success State & Expired Link state views. |
| 5 | `upay_services_profile_settings` | Profile Settings | Profile photo upload/URL/remove, Profile Information form, Change Password form, Email OTP verification controls, Logout action. |
| 6 | `upay_services_super_admin_dashboard` | Super Admin Dashboard | Timeframe filters (`Today`, `Last 7 Days`, `Last 30 Days`, `This Month`, `Custom`), KPI summary cards, Pending Approval Requests table + `approvalModal`, Recent Customer Inquiries table, Website Content & Portal Modules grid, Administrative Quick Dispatch, Recent Activity & Audit Trail table. |
| 7 | `upay_services_services_categories_management` | Services & Categories Management | Service Catalogue table (`Seq`, `Service Code & Title`, `Assigned Taxonomy`, `Prerequisites / Gateway`, `Featured`, `Status`, `Last Modified`, `Actions`), `+ Create Category` (`categoryModal`), `+ Add New Service` (`service-modal` drawer), Reorder Taxonomies, Export Catalogue. |
| 8 | `upay_services_hero_faq_management` | Hero & FAQ Management | Two tabs: `Hero Section Management` (banners table, `modal-hero-form`, `modal-hero-view`, `modal-hero-preview`, image upload/URL) and `FAQ Management` (`modal-faq-form`, `modal-faq-view`, `modal-faq-preview`, `modal-faq-categories`), plus `Access Restricted` banner for non-Super Admin protected actions. |
| 9 | `upay_services_announcement_management` | Announcement Management | Notice table (`Announcement ID`, `Title`, `Short Description`, `Start Date`, `End Date`, `Display Position`, `Status`, `Actions`), Live Home Page Notice Preview (`Slider` / `Scrolling List`), `modal-ann-form`, `modal-ann-view`, `modal-ann-confirm`. |
| 10 | `upay_services_offers_management` | Offers Management | Offers table (`Offer ID`, `Offer Title`, `Offer Image`, `Discount / Offer Details`, `Start Date`, `End Date`, `Status`, `Actions`), Live Offers Preview (`Card Grid` / `Slider`), `modal-off-form` (with image upload/URL), `modal-off-view`, `modal-off-confirm`. |
| 11 | `upay_services_testimonials_management` | Testimonials Management | Testimonials table (`Testimonial ID`, `Customer Photo`, `Customer Name`, `Service Name`, `Review / Feedback`, `Rating`, `Date`, `Status`, `Actions`), Live Testimonials Preview (`Card Grid` / `Slider`), `modal-tst-form` (photo upload/URL), `modal-tst-view`, `modal-tst-confirm`. |
| 12 | `upay_services_leadership_team_management` | Leadership & Team Management | Team table (`Member ID`, `Profile Photo`, `Name`, `Designation`, `Department`, `Member Type`, `Display Order`, `Status`, `Actions`), Live About Us Preview, `modal-ltm-form` (photo upload/URL), `modal-ltm-view`, `modal-ltm-confirm`. |
| 13 | `upay_services_gallery_management` | Gallery Management | Two tabs: `Gallery Images` and `Albums & Categories`, Live About Us Gallery Preview, `modal-img-form` (upload/URL), `modal-album-form`, `modal-lightbox`, `modal-gal-confirm`. |
| 14 | `upay_services_branch_management` | Branch Management | Branch table (`Branch ID`, `Branch Name`, `Image`, `Branch Phone`, `City`, `Address`, `Working Hours`, `Status`, `Actions`), Live Contact Us Branch Preview, `modal-branch-form` (image upload/URL), `modal-branch-details`, `modal-confirm`. |
| 15 | `upay_services_employee_management` | Employee Management | Employee table (`Employee ID`, `Profile & Employee Name`, `Designation`, `Department`, `Joining Date`, `Contact Number`, `Status`, `Actions`), `modal-add-employee` (file upload/URL), `modal-view-details`, `modal-deactivate-confirm`, Export CSV / Report. |
| 16 | `upay_services_intern_management` | Intern Management | Intern table (`Intern ID`, `Profile & Intern Name`, `Internship Role`, `Start Date`, `End Date`, `Contact`, `Status`, `Actions`), `modal-add-intern` (image upload/URL), `modal-view-details`, `modal-card`, `modal-deactivate`, Export Cohort CSV. |
| 17 | `upay_services_customer_management` | Customer / Inquiry Management | KPI summary strip, Inquiry table (`Inquiry ID`, `Customer Name`, `Mobile Number`, `Selected Course / Service`, `Inquiry Date`, `Source`, `Assigned Staff`, `Follow-up Date`, `Status`, `Actions`), Follow-up filter tabs (`Today's Follow-ups`, `Upcoming`), `modal-add-edit-inquiry`, `modal-view-inquiry`, `modal-confirm-action`, Export CSV. |
| 18 | `upay_services_certificate_management` | Certificate Management | 4 tabs: `Internship Certificates`, `Employee Certificates`, `Experience Letters`, `Certificate Verification`; 3 issue modals (`modal-intern`, `modal-emp`, `modal-exp`), `modal-preview`, `modal-confirm`, plus `Access Restricted — Super Admin Only` gate. |
| 19 | `upay_services_user_access_management` | User & Access Management | 3 tabs: `User Management`, `Roles & Permissions` (15-module matrix), `Permission Change Requests`; `modal-user-form` (photo upload/URL), `modal-user-profile`, `modal-new-request`, `modal-request-detail`, `modal-confirm`, plus `Role Management Restricted` gate. |
| 20 | `upay_services_administrative_control` | Administrative Control | `Approval Requests` table (`modal-req-details`), `Administrative Activity Logs` table (`modal-log-details`), `modal-confirm`, `Access Restricted — Super Admin Only` gate. |
| 21 | `upay_services_public_certificate_verification` | Public Certificate Verification | Certificate ID input, Scan QR Code button, 4 verification result states (`Valid`, `Revoked`, `Invalid Format`, `Not Found`). *(Note: Public Website already implements `/verify-certificate/` and `GET /api/certificates/verify/`.)* |

---

## 3. Missing or Incomplete Screens & UI Gaps

Comparing the 21 exported screens against `ADMIN_PANEL_MODULE_MAPPING.md` (20 planned modules) and the existing `public_website/` models reveals:

1. **Modules in `ADMIN_PANEL_MODULE_MAPPING.md` Without a Dedicated Exported HTML Screen:**
   - **Site Configuration (`SiteConfig`)** — Module #2 in mapping; no dedicated screen in `admin_panel/ui/`.
   - **Legal Policy Management (`LegalPolicy`)** — Module #14 in mapping; no dedicated screen in `admin_panel/ui/`.
   - **Registration & Certification Management (`RegistrationCertification`)** — Module #15 in mapping; no dedicated screen in `admin_panel/ui/`.
   - **Company Statistics (`CompanyStat`)** — Module #16 in mapping; no dedicated screen in `admin_panel/ui/`.
   - **SEO Metadata (`SEOMetadata`)** — Mentioned in Module #20 (`Administrative Controls`) of mapping; no UI section in `upay_services_administrative_control/code.html`. *(Public Website retains SEO; Admin Panel itself must not be SEO-indexed.)*
   - **Tracking Lockout Reset / Access Logs (`TrackingAttemptState`, `TrackingAccessLog`)** — Mentioned in Module #20; no UI section in `upay_services_administrative_control/code.html`. *(Note: Do not connect BigRock tracking database or API.)*
2. **Error Pages (Intentionally Omitted from Stitch Export):**
   - `admin_panel/ui/` has no 400/401/403/404/500 error screens because they are already implemented in `public_website/` and will be reused (see Section 5).
3. **Incomplete Interactions in Existing Screens:**
   - All 21 screens use hardcoded JS mock data and `onsubmit="event.preventDefault();"` without REST API calls, loading/error states, or Firebase token headers.
   - Sidebar navigation links (`<a href="javascript:void(0)">` / `<button>`) are not yet wired to real Admin Panel routes.
   - `upay_services_admin_panel_login_sign_in/code.html` has Email/Password + Forgot Password, but does not include a Google Sign-In button (must be confirmed with stakeholder before adding, as UI redesign is prohibited).

---

## 4. UI-to-Model & API Mapping (All 21 Screens & 20 Modules)

| Admin Screen / Module | Existing UI (`admin_panel/ui/`) | Existing Django Model (`public_website/`) | Existing Public API (`public_website/`) | Required Admin CRUD API (`/api/admin/...`) | Auth & RBAC Requirement | File Upload Requirement | Database / Model Changes Needed |
|---|---|---|---|---|---|---|---|
| **Login / Auth / OTP / Password Reset / Profile** | `admin_panel_login_sign_in`, `admin_email_otp_auth_states`, `forgot_password`, `create_a_new_password`, `profile_settings` | `auth.User` (0 rows currently) | None | `GET/PATCH /api/admin/auth/me/`, `POST /api/admin/auth/logout/`, `POST /api/admin/auth/otp/verify/` (if backend-tracked) | Public login entry $\rightarrow$ Firebase ID Token (`Bearer`) for `/me/` & profile | Profile photo upload (`POST /api/admin/uploads/`) | **New:** `AdminUserProfile` (Firebase UID, role, `is_active`, phone, photo, `last_login_at`). |
| **1. Dashboard** | `super_admin_dashboard` | Aggregates `Inquiry`, `Service`, `Branch`, `TrackingAccessLog`, etc. | None | `GET /api/admin/dashboard/summary/` (with timeframe filter) | Authenticated (`super_admin`, `admin`, `staff` with `dashboard:view`) | None | None for KPIs; needs `ApprovalRequest` & `AdminAuditLog` for dashboard tables. |
| **2. Site Configuration** | *Missing dedicated screen* | `website.models.SiteConfig` | `GET /api/site-config/` | `GET/PATCH /api/admin/site-config/` | `super_admin`, `admin` (`website:manage`) | `welcome_image`, `about_image`, `about_story_image` | None (`SiteConfig` already exists). |
| **3. Homepage Management** | Covered across `hero_faq`, `announcement`, `offers`, `testimonials`, `services_categories` | `HeroSlide`, `Service`, `NoticeAnnouncement`, `OfferPromotion`, `Testimonial`, `FAQ` | `GET /api/home/` | Handled by respective module APIs below | Per-module RBAC | Per-module image uploads | Optional `HomeContentBlock` only if static copy becomes editable. |
| **4. Hero Slider & FAQ** | `hero_faq_management` | `HeroSlide`, `FAQ` | `GET /api/home/`, `GET /api/about/` | `GET/POST /api/admin/hero-slides/`, `PATCH/DELETE /api/admin/hero-slides/<id>/`, `POST .../reorder/`; `GET/POST /api/admin/faqs/`, `PATCH/DELETE /api/admin/faqs/<id>/` | `hero-faq` (`admin`: View/Add/Edit/Manage; `staff`: View/Edit; protected delete requires `super_admin` or `ApprovalRequest`) | Hero banner `image` upload | **Additive fields:** `HeroSlide` (`start_date`, `end_date` optional); `FAQ` (`category` / `page_scope` alignment). |
| **5. About Us Management** | Covered via `leadership_team`, `gallery` *(missing `RegistrationCertification` & `CompanyStat` UI)* | `TeamMember`, `RegistrationCertification`, `CompanyStat`, `GalleryItem`, `SiteConfig` | `GET /api/about/` | Handled by respective module APIs | Per-module RBAC | Team photo & Gallery image uploads | None for existing models. |
| **6 & 7. Services & Categories** | `services_categories_management` | `ServiceCategory`, `Service` | `GET /api/services/` | `GET/POST /api/admin/categories/`, `PATCH/DELETE .../`, `POST .../reorder/`; `GET/POST /api/admin/services/`, `PATCH/DELETE .../`, `PATCH .../toggle-featured/` | `website` (`admin`: View/Add/Edit/Manage; `staff`: View/Edit) | Service `image` upload | **Additive field:** `Service.service_code` (UI shows `SRV-101`). |
| **8. Branch Management** | `branch_management` | `website.models.Branch` | `GET /api/branches/` | `GET/POST /api/admin/branches/`, `PATCH/DELETE /api/admin/branches/<id>/` | `branches` (`admin`: full; `staff`: View) | Branch `photo` upload | None (`Branch` already has `working_hours`, `weekly_off`, `photo`, etc.). |
| **9. Team Management** | `leadership_team_management` | `website.models.TeamMember` | `GET /api/about/` | `GET/POST /api/admin/team/`, `PATCH/DELETE /api/admin/team/<id>/` | `leadership` (`admin`: full; `staff`: View) | TeamMember `photo` upload | **Additive field:** `TeamMember.department` (UI includes Department column). |
| **10. Gallery Management** | `gallery_management` | `website.models.GalleryItem` | `GET /api/about/` | `GET/POST /api/admin/gallery/`, `PATCH/DELETE /api/admin/gallery/<id>/`, `GET/POST /api/admin/gallery-albums/` | `gallery` (`admin`: full; `staff`: View/Add) | Gallery `image` upload | **Optional:** `GalleryAlbum` model (or normalize `GalleryItem.category`). |
| **11. Testimonials / Reviews** | `testimonials_management` | `website.models.Testimonial` | `GET /api/home/` | `GET/POST /api/admin/testimonials/`, `PATCH/DELETE /api/admin/testimonials/<id>/` | `testimonials` (`admin`: full; `staff`: View/Edit) | Customer `photo` upload | **Additive fields:** `Testimonial.customer_photo`, `service_name`, `designation`, `review_date`. |
| **12. Notices & Announcements** | `announcement_management` | `website.models.NoticeAnnouncement` | `GET /api/home/` | `GET/POST /api/admin/notices/`, `PATCH/DELETE /api/admin/notices/<id>/` | `announcements` (`admin`: full; `staff`: View/Add) | None | **Additive field:** `NoticeAnnouncement.display_position` (`slider`/`scrolling`). |
| **13. Offers Management** | `offers_management` | `website.models.OfferPromotion` | `GET /api/home/` | `GET/POST /api/admin/offers/`, `PATCH/DELETE /api/admin/offers/<id>/` | `offers` (`admin`: full; `staff`: View) | Offer `banner_image` upload | **Additive fields:** `OfferPromotion.start_date`, `discount_label`. |
| **14. Legal Policy Management** | *Missing dedicated screen* | `website.models.LegalPolicy` | Template views only (`/privacy-policy/`, etc.) | `GET/POST /api/admin/legal-policies/`, `PATCH /api/admin/legal-policies/<id>/`, `POST .../approve/` | `super_admin` for `is_approved` & `is_published` gate | None | None (`LegalPolicy` already exists). |
| **15. Registration & Certification** | *Missing dedicated screen* | `website.models.RegistrationCertification` | `GET /api/about/` | `GET/POST /api/admin/registrations/`, `PATCH/DELETE /api/admin/registrations/<id>/` | `super_admin` / `admin` (`is_public_approved` gate) | `document_file` upload | None (`RegistrationCertification` already exists). |
| **16. Company Statistics** | *Missing dedicated screen* | `website.models.CompanyStat` | `GET /api/about/` | `GET/POST /api/admin/stats/`, `PATCH/DELETE /api/admin/stats/<id>/` | `super_admin` / `admin` (`is_verified` gate) | None | None (`CompanyStat` already exists). |
| **17. Customer / Inquiry Management** | `customer_management` | `website.models.Inquiry` | `POST /api/inquiries/` (Create only) | `GET/POST /api/admin/inquiries/`, `GET/PATCH/DELETE /api/admin/inquiries/<id>/`, `GET /api/admin/inquiries/export/` | `customers` (`admin`: full; `staff`: View/Add/Edit) | None | **Additive fields:** `Inquiry.source`, `assigned_staff` (FK to `AdminUserProfile`), `follow_up_date`, `internal_notes`. |
| **18. Certificate, Employee & Intern Management** | `certificate_management`, `employee_management`, `intern_management`, `public_certificate_verification` | `website.models.CertificateRecord` | `GET /api/certificates/verify/` | `GET/POST/PATCH/DELETE /api/admin/employees/`, `/api/admin/interns/`, `/api/admin/certificates/`, `/api/admin/experience-letters/` | **Protected (`super_admin` ONLY)** (`employees`, `interns`, `certificates`) | Employee & Intern `photo` uploads | **New models:** `Employee`, `Intern`, `ExperienceLetter` (or extend `CertificateRecord` with `category`, `employee`/`intern` FK). |
| **19. User & Role Management** | `user_access_management` | `auth.User`, `auth.Group` | None | `GET/POST/PATCH /api/admin/users/`, `GET/PATCH /api/admin/roles/matrix/`, `GET/POST /api/admin/permission-requests/` | **Protected (`super_admin` full; `admin` limited View/Add)** | User `photo` upload | **New models:** `AdminUserProfile`, `ModulePermission` (or JSON/M2M), `PermissionChangeRequest`. |
| **20. Administrative Control** | `administrative_control` | `django_admin_log`, `SEOMetadata`, `TrackingAttemptState`, `TrackingAccessLog` | None | `GET /api/admin/audit-logs/`, `GET/POST /api/admin/approvals/<id>/approve|reject/`, `GET/PATCH /api/admin/seo/`, `GET/POST /api/admin/tracking/lockouts/` | **Protected (`super_admin` ONLY)** (`admin-control`) | None | **New models:** `AdminAuditLog`, `ApprovalRequest`. *(Do not connect BigRock API/DB.)* |

---

## 5. Existing Error-Page Reuse Plan

The Public Website already implements a complete, Stitch-aligned error-handling system in `public_website/`:
- **Template:** `public_website/website/templates/website/error.html` (extends `website/base.html`, renders `error.code`, `error.subtitle`, `error.title`, `error.description`, `error.guidance`, `error.icon`, and `Go to Homepage` / `Try Again` / `Go Back` actions).
- **Catalog & Renderer:** `public_website/website/middleware.py` defines `ERROR_CATALOG` for 11 HTTP codes (`400, 401, 403, 404, 405, 408, 429, 500, 502, 503, 504`), `render_http_error(request, status_code)`, and `CustomHTTPErrorMiddleware`.
- **Handlers & Routes:** `public_website/config/urls.py` registers `handler400`, `handler403`, `handler404`, `handler500`, and `public_website/website/urls.py` exposes `/errors/<int:code>/`.

### Recommended Reuse Strategy for the Admin Panel
1. **Do NOT duplicate error-page designs** inside `admin_panel/ui/`.
2. **Backend API Error Responses:** Keep `/api/admin/*` returning standardized JSON via `website.exceptions.custom_drf_exception_handler` (already configured in `config/settings.py`), so the Admin Panel SPA/JS can handle `401` (redirect to login), `403` (show Access Restricted state), and `404`/`500` cleanly.
3. **Browser / Route-Level Error Pages:**
   - If the Admin Panel is served behind the same domain/reverse proxy or Django shell, route unmatched HTML error statuses (`400`, `401`, `403`, `404`, `500`, `502`, `503`, `504`) to `public_website`'s existing `render_http_error` / `/errors/<code>/` endpoint (or reuse `error.html` directly if Django serves the Admin shell).
   - Ensure `error.html` / `render_http_error` accepts an optional context flag (e.g., `is_admin_context` or `home_url`) or falls back safely so an authenticated admin hitting `403`/`404` can navigate back to the Admin Dashboard without exposing internal Admin routes to unauthenticated visitors.
   - Keep `CustomHTTPErrorMiddleware` skipping `/api/*` so JSON API responses are never replaced with HTML.

---

## 6. Authentication, RBAC & Security Architecture

### 6.1 Firebase Authentication + Django Backend Verification
1. **Frontend (`admin_panel/ui/`):** User signs in via Firebase Authentication JS SDK (Email/Password on `upay_services_admin_panel_login_sign_in`, Password Reset via Firebase `sendPasswordResetEmail` on `upay_services_forgot_password` / `confirmPasswordReset` on `upay_services_create_a_new_password`, and Email OTP / MFA verification on `upay_services_admin_email_otp_auth_states`). If Google Sign-In is enabled later in Firebase, it must be restricted to pre-provisioned `AdminUserProfile` accounts (no open self-registration).
2. **Backend (`public_website/`):**
   - Install `firebase-admin` SDK in `public_website/requirements.txt` and initialize via environment variables / service account path (never committed to Git).
   - Implement a custom DRF `FirebaseIDTokenAuthentication(BaseAuthentication)` class that extracts `Authorization: Bearer <id_token>`, verifies signature, expiry, audience, and revocation (`check_revoked=True`) via `firebase_admin.auth.verify_id_token()`, and resolves the matching `AdminUserProfile` (and linked `auth.User`).

### 6.2 `AdminUserProfile` & Three-Tier RBAC
- **`AdminUserProfile` Model (MySQL):**
  - `user` (`OneToOneField` to `auth.User`), `firebase_uid` (`CharField`, unique), `employee_code` / `user_code` (`USR-101`), `mobile_number`, `photo`, `role` (`super_admin` | `admin` | `staff`), `is_active` (`BooleanField`), `module_permissions` (JSON/relational mapping for `Staff` granular actions: `view`, `add`, `edit`, `manage`), `last_login_at`.
- **Active/Inactive Enforcement:**
  - Every authenticated request checks `profile.is_active` and `profile.user.is_active`. Inactive users receive `HTTP 403 Forbidden` even with a valid Firebase token.
- **Role Enforcement (DRF Permission Classes):**
  - **Super Admin:** Full access to all 15 UI modules, including protected modules (`employees`, `interns`, `certificates`, `user-roles`, `admin-control`), `LegalPolicy` approval/publish, `ApprovalRequest` approve/reject, and destructive deletes.
  - **Admin:** Manage standard content & inquiry modules; cannot access `employees`, `interns`, `certificates`, or `admin-control`; limited `View/Add` on `user-roles`; protected hide/delete actions create an `ApprovalRequest` instead of executing immediately.
  - **Staff:** Strictly scoped by granular per-module permissions (`View`, `Add`, `Edit`) stored in `AdminUserProfile`; denied access (`403`) to all other endpoints.

### 6.3 CORS & SEO / Privacy Guardrails
- **CORS (`django-cors-headers`):** Install and configure `CORS_ALLOWED_ORIGINS` (strictly whitelisted Admin Panel origin(s) only, `CORS_ALLOW_CREDENTIALS = False` since Bearer tokens are used, `CORS_ALLOW_HEADERS` including `Authorization`).
- **SEO & Public Visibility:**
  - **No SEO optimization** for Admin Panel pages; **no** Admin routes in `website/views.py` `sitemap_xml_view`.
  - Add `<meta name="robots" content="noindex, nofollow">` to all Admin Panel HTML pages and `X-Robots-Tag: noindex, nofollow` header on Admin responses.
  - Keep `Disallow: /admin/` and `Disallow: /api/` in `robots.txt`, while enforcing **server-side authentication and RBAC** on every `/api/admin/*` endpoint (never relying on `robots.txt` or `noindex` for security).
  - Public Website SEO (`SEOMetadata`, `sitemap.xml`, `robots.txt` for public pages) remains completely intact.

---

## 7. Missing Admin CRUD & Supporting APIs

All new endpoints should live under `/api/admin/` inside `public_website/` (e.g., a dedicated `admin_api` app or `website/admin_api_views.py` routed via `config/urls.py`):

1. **Auth & Profile:** `GET/PATCH /api/admin/auth/me/`, `POST /api/admin/auth/logout/`
2. **Dashboard:** `GET /api/admin/dashboard/summary/` (KPI counts, timeframe filters, recent inquiries, pending approvals, recent audit logs)
3. **File & Image Uploads:** `POST /api/admin/uploads/` (validates MIME type, file signature, max size, randomized filename; returns media URL)
4. **Website & Content CRUDs:**
   - `GET/PATCH /api/admin/site-config/`
   - `GET/POST /api/admin/categories/`, `PATCH/DELETE /api/admin/categories/<id>/`, `POST /api/admin/categories/reorder/`
   - `GET/POST /api/admin/services/`, `PATCH/DELETE /api/admin/services/<id>/`, `PATCH /api/admin/services/<id>/toggle-featured/`
   - `GET/POST /api/admin/hero-slides/`, `PATCH/DELETE /api/admin/hero-slides/<id>/`, `POST /api/admin/hero-slides/reorder/`
   - `GET/POST /api/admin/faqs/`, `PATCH/DELETE /api/admin/faqs/<id>/`
   - `GET/POST /api/admin/notices/`, `PATCH/DELETE /api/admin/notices/<id>/`
   - `GET/POST /api/admin/offers/`, `PATCH/DELETE /api/admin/offers/<id>/`
   - `GET/POST /api/admin/testimonials/`, `PATCH/DELETE /api/admin/testimonials/<id>/`
   - `GET/POST /api/admin/team/`, `PATCH/DELETE /api/admin/team/<id>/`
   - `GET/POST /api/admin/gallery/`, `PATCH/DELETE /api/admin/gallery/<id>/`
   - `GET/POST /api/admin/branches/`, `PATCH/DELETE /api/admin/branches/<id>/`
   - `GET/POST /api/admin/legal-policies/`, `PATCH /api/admin/legal-policies/<id>/`, `POST /api/admin/legal-policies/<id>/approve/`
   - `GET/POST /api/admin/registrations/`, `PATCH/DELETE /api/admin/registrations/<id>/`
   - `GET/POST /api/admin/stats/`, `PATCH/DELETE /api/admin/stats/<id>/`
   - `GET/PATCH /api/admin/seo/`
5. **Customer / Inquiry Management:** `GET/POST /api/admin/inquiries/`, `GET/PATCH/DELETE /api/admin/inquiries/<id>/`, `GET /api/admin/inquiries/export/`
6. **Super Admin Protected Modules:**
   - `GET/POST/PATCH/DELETE /api/admin/employees/`
   - `GET/POST/PATCH/DELETE /api/admin/interns/`
   - `GET/POST/PATCH/DELETE /api/admin/certificates/` (+ experience letters)
   - `GET/POST/PATCH /api/admin/users/`, `GET/PATCH /api/admin/roles/matrix/`, `GET/POST /api/admin/permission-requests/`
   - `GET /api/admin/audit-logs/`, `GET /api/admin/approvals/`, `POST /api/admin/approvals/<id>/approve/`, `POST /api/admin/approvals/<id>/reject/`
   - `GET/POST /api/admin/tracking/lockouts/` (view/reset `TrackingAttemptState` & view `TrackingAccessLog` only — no BigRock DB/API connection).

---

## 8. Database Changes Required (Single MySQL Database via `public_website/`)

All migrations must be generated and applied exclusively from `public_website/`:

1. **New Models Required:**
   - `AdminUserProfile` (Firebase UID, role, `is_active`, granular permissions, phone, photo, `last_login_at`).
   - `AdminAuditLog` (actor `AdminUserProfile`, action type, target module, reference ID, summary, outcome, IP, timestamp).
   - `ApprovalRequest` (requester, role, action summary, target module, target model/object ID, reason, status `pending`/`approved`/`rejected`, reviewed_by, reviewed_at).
   - `PermissionChangeRequest` (for `User & Access Management` permission change workflow, or unified with `ApprovalRequest`).
   - `Employee` (employee code, name, designation, department, joining_date, phone, email, address, photo, verification_notes, status).
   - `Intern` (intern code, name, role, college/course, start_date, end_date, phone, email, address, mentor_notes, photo, status).
   - `ExperienceLetter` (or extend `CertificateRecord` with `category` [`intern`/`employee`/`experience`], `employee` FK, `intern` FK, `start_date`, `completion_date`, `remarks`).
2. **Additive Fields on Existing Models (Preserve All Existing Data):**
   - `Inquiry`: `source`, `assigned_staff` (FK $\rightarrow$ `AdminUserProfile`, `SET_NULL`), `follow_up_date`, `internal_notes`.
   - `Service`: `service_code` (optional unique/indexed code like `SRV-101`).
   - `HeroSlide`: `start_date`, `end_date` (optional scheduling).
   - `NoticeAnnouncement`: `display_position` (`slider` / `scrolling`).
   - `OfferPromotion`: `start_date`, `discount_label`.
   - `Testimonial`: `customer_photo`, `service_name`, `designation`, `review_date`.
   - `TeamMember`: `department`.
3. **Documentation Note:**
   - `DATABASE_ERD.md` mentions "29 tables" in the header while the Mermaid diagram depicts 24 tables; update the ERD after the new Phase 2 migrations are created.

---

## 9. Recommended Development Sequence

Execute in strict order after approval:

1. **Authentication & RBAC:** Install `firebase-admin` and `django-cors-headers` in `public_website/`; implement `FirebaseIDTokenAuthentication`, `AdminUserProfile`, role/permission classes (`SuperAdminOnly`, `ModulePermission`), and `CORS_ALLOWED_ORIGINS`.
2. **New Backend Models & Migrations:** Add `AdminUserProfile`, `AdminAuditLog`, `ApprovalRequest`, `Employee`, `Intern`, and additive fields on existing `website` models; run `makemigrations` and `migrate` on MySQL.
3. **Admin CRUD APIs:** Build `/api/admin/*` ViewSets/APIViews with serializer validation, `AdminAuditLog` recording, and `ApprovalRequest` interception for protected `Admin` delete/hide actions.
4. **File & Image Upload APIs:** Implement `POST /api/admin/uploads/` with strict MIME/magic-byte/size validation and randomized filenames under `MEDIA_ROOT`.
5. **Dashboard Summary API:** Implement `GET /api/admin/dashboard/summary/` with timeframe filtering and RBAC-scoped widgets.
6. **Existing Admin UI Integration:** Wire a shared JS API client + Firebase Auth SDK into `admin_panel/ui/` without changing the visual design; add `<meta name="robots" content="noindex, nofollow">`; wire real error-page reuse from `public_website/`.
7. **Public Website Content Synchronization:** Verify that Admin CRUD updates immediately reflect on `public_website` pages (`/`, `/about/`, `/services/`, `/contact/`, `/verify-certificate/`) respecting `is_active`, `has_consent`, `is_public_approved`, `is_approved`/`is_published`, and `expires_at` filters.
8. **Testing & Security Verification:** Add automated Django tests for Firebase token verification, inactive user lockout (`403`), `Super Admin` vs `Admin` vs `Staff` RBAC boundaries, file upload validation, approval workflows, CORS headers, `noindex` directives, and regression checks on existing `public_website` & `tracking` test suites.
