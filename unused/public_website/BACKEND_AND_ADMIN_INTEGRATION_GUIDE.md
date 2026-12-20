# UPAY SERVICES — Backend Architecture, MySQL Schema & Future Admin Portal Integration Guide

This document describes the **UPAY SERVICES Public Website** backend (`Django` + `Django REST Framework` + `MySQL`) so that the separate **Admin Portal** (Phase 2) can integrate directly with the same database and API architecture without creating duplicate models, conflicting schemas, or redundant services.

---

## 1. System Boundary & Architecture

- **Current Phase (Public Website Only):**
  - Public HTML5 / CSS3 / Vanilla JS frontend served by Django templates (`website/templates/website/`).
  - Public read-only DRF APIs (`/api/site-config/`, `/api/home/`, `/api/about/`, `/api/services/`, `/api/branches/`, `/api/certificates/verify/`) plus public write/action endpoints (`/api/captcha/`, `/api/inquiries/`, `/api/tracking/init/`, `/api/tracking/verify/`, `/api/tracking/status/`, `/api/tracking/reset/`).
  - Local **MySQL** database (`upay_public_db`) configured via environment variables in `.env` (see `.env.example` and `config/settings.py`).
- **External Application Tracking Server:**
  - Application records are **not** stored in `upay_public_db`.
  - Django communicates with the external tracking server over REST (`tracking/external_client.py`), while keeping server-side lockout state (`tracking_trackingattemptstate`) and privacy-safe access logs (`tracking_trackingaccesslog`) in `upay_public_db`.
- **Phase 2 (Separate Admin Portal Project):**
  - Will live in a separate project folder and domain/subdomain.
  - Will authenticate staff via **Firebase Authentication** (server-side token verification + SQL-backed role/permission checks) and manage all dynamic public content in `upay_public_db` via authenticated `/api/admin/...` DRF endpoints added to this backend (or via shared database access without duplicating model definitions).

---

## 2. Local MySQL Configuration

- **Engine:** `django.db.backends.mysql` (via `PyMySQL`, `utf8mb4` / `STRICT_TRANS_TABLES`)
- **Database Name (`DB_NAME`):** `upay_public_db`
- **Database User (`DB_USER`):** `upay_web`
- **Host (`DB_HOST`):** `127.0.0.1`
- **Port (`DB_PORT`):** `3306`
- **Password (`DB_PASSWORD`):** Stored in `.env` (gitignored; never committed or exposed to frontend).

---

## 3. Database Schema & Models

All `website` models inherit `created_at` and `updated_at` timestamps from `TimeStampedModel`. Public APIs **strictly filter** for active, consented, approved, and unexpired records.

### 3.1 `website` App Tables

| Model | MySQL Table | Key Fields | Public Visibility Rule |
|---|---|---|---|
| `SiteConfig` | `website_siteconfig` | `brand_name`, `tagline`, `official_email`, `website_url`, `primary_phone`, `whatsapp_number`, `office_address`, `working_hours`, `instagram_url`, `facebook_url`, `linkedin_url`, `x_url`, `youtube_url`, `welcome_image`, `about_image`, `about_story_image`, `is_active` | Latest record with `is_active=True`; blank social/contact fields remain hidden. |
| `HeroSlide` | `website_heroslide` | `title`, `description`, `image`, `image_url`, `cta_label`, `cta_url`, `secondary_cta_label`, `secondary_cta_url`, `display_order`, `is_active` | `is_active=True`, ordered by `display_order, id` (max 5 on homepage). |
| `ServiceCategory` | `website_servicecategory` | `name`, `slug` (unique), `description`, `icon_name`, `display_order`, `is_active` | `is_active=True`, ordered by `display_order, name`. |
| `Service` | `website_service` | `category_id` (FK $\rightarrow$ `ServiceCategory`), `name`, `slug` (unique), `short_description`, `image`, `image_url`, `icon_name`, `cta_label`, `turnaround_note`, `detail_page_url`, `has_detail_page`, `introduction`, `eligibility`, `required_documents`, `process_steps`, `fees_note`, `processing_time`, `important_notes`, `disclaimer`, `is_featured`, `display_order`, `is_active` | `is_active=True` and `category.is_active=True`; homepage featured uses `is_featured=True` (max 6). |
| `Branch` | `website_branch` | `name`, `code`, `address_line`, `locality`, `city`, `state`, `pin_code`, `phone`, `whatsapp`, `email`, `working_hours`, `weekly_off`, `map_url`, `photo`, `public_contact_person`, `display_order`, `is_active` | `is_active=True`, ordered by `display_order, name`. |
| `TeamMember` | `website_teammember` | `name`, `designation`, `tier` (`founder`/`leadership`/`member`), `short_bio`, `photo`, `linkedin_url`, `display_order`, `has_publish_consent`, `is_active` | `is_active=True` **AND** `has_publish_consent=True`. |
| `RegistrationCertification` | `website_registrationcertification` | `name`, `issuing_authority`, `registration_number`, `status_label`, `document_url`, `document_file`, `display_order`, `is_public_approved`, `is_active` | `is_active=True` **AND** `is_public_approved=True`. |
| `CompanyStat` | `website_companystat` | `label`, `value`, `date_context`, `display_order`, `is_verified`, `is_active` | `is_active=True` **AND** `is_verified=True`. |
| `NoticeAnnouncement` | `website_noticeannouncement` | `label`, `title`, `summary`, `status_label`, `cta_label`, `cta_url`, `publish_date`, `expires_at`, `display_order`, `is_active` | `is_active=True` AND (`expires_at IS NULL` OR `expires_at > now()`). |
| `OfferPromotion` | `website_offerpromotion` | `label`, `title`, `description`, `validity_text`, `promo_code`, `terms`, `cta_label`, `cta_url`, `banner_image`, `expires_at`, `display_order`, `is_active` | `is_active=True` AND (`expires_at IS NULL` OR `expires_at > now()`). |
| `Testimonial` | `website_testimonial` | `customer_name`, `location`, `quote`, `rating`, `has_consent`, `display_order`, `is_active` | `is_active=True` **AND** `has_consent=True`. |
| `FAQ` | `website_faq` | `question`, `answer`, `page_scope` (`home`/`contact`/`both`), `display_order`, `is_active` | `is_active=True`, filtered by `page_scope`. |
| `GalleryItem` | `website_galleryitem` | `title`, `caption`, `category`, `image`, `image_url`, `display_order`, `is_active` | `is_active=True`. |
| `Inquiry` | `website_inquiry` | `reference_id` (unique), `full_name`, `mobile_number`, `email`, `service_category_id` (FK $\rightarrow$ `ServiceCategory`, nullable), `service_name_snapshot`, `message`, `privacy_consent`, `status` (`new`/`in_review`/`resolved`), `notification_sent`, `client_ip` | Write-only from public site; read/managed in Admin Panel. |
| `LegalPolicy` | `website_legalpolicy` | `slug` (unique), `title`, `body_html`, `effective_date`, `is_approved`, `is_published` | `is_approved=True` **AND** `is_published=True`. |
| `CertificateRecord` | `website_certificaterecord` | `certificate_number` (unique), `recipient_name`, `certificate_type`, `issuing_organization`, `issue_date`, `status` (`valid`/`revoked`), `is_public_verifiable` | `is_public_verifiable=True`. |
| `SEOMetadata` | `website_seometadata` | `page_key` (unique), `meta_title`, `meta_description`, `canonical_url`, `robots_directive` | Looked up per `page_key`. |

### 3.2 `tracking` App Tables

| Model | MySQL Table | Key Fields | Purpose |
|---|---|---|---|
| `TrackingAttemptState` | `tracking_trackingattemptstate` | `identifier_type` (`app_number`/`mobile`), `identifier_hash` (HMAC-SHA256), `failed_attempts`, `lockout_tier` (`0`/`1`/`2`), `locked_until`, `last_attempt_at` | Server-side enforcement of 5-failure 30-min lockout and extended 24-hour lockout. |
| `TrackingAccessLog` | `tracking_trackingaccesslog` | `application_number_masked`, `outcome` (`verified`/`no_match`/`locked`/`external_error`), `flow` (`flow_a`/`flow_b`), `client_ip`, `created_at` | Privacy-safe audit trail (never logs full mobile numbers). |

---

## 4. Public Website DRF API Endpoints

### 4.1 Content & Catalogue APIs

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/site-config/` | Returns active `SiteConfig` (brand, confirmed contact details, non-blank social links). |
| `GET` | `/api/home/` | Returns `hero_slides`, `categories`, `featured_services`, `notices`, `offers`, `testimonials`, and `faqs`. |
| `GET` | `/api/about/` | Returns `team`, `registrations`, `stats`, and `gallery`. |
| `GET` | `/api/services/?category=<slug>&q=<query>` | Returns active `categories` (with `service_count`) and filtered `services`. |
| `GET` | `/api/branches/` | Returns active `branches` and `faqs` scoped to `contact`/`both`. |
| `GET` | `/api/certificates/verify/?number=<cert_no>` | Verifies a public-verifiable certificate (`200` / `400` / `404`). |

### 4.2 Inquiry & CAPTCHA APIs

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/captcha/` | Generates a 5-character SVG CAPTCHA stored in server session (5-min TTL, one-time use). |
| `POST` | `/api/inquiries/` | Throttled (`10/hour`). Validates `full_name`, 10-digit Indian `mobile_number`, optional `email`, `service_category_id`, `message`, `privacy_consent`, and `captcha_code`. Persists `Inquiry` and returns `201` with server-generated `reference_id`. |

### 4.3 Application Tracking APIs (Flow A & Flow B)

| Method | Endpoint | Purpose |
|---|---|---|
| `POST` | `/api/tracking/init/` | **Flow A Step 1:** Validates `application_number` format, checks active lockout, stores locked reference in session, returns `redirect_url: "/track/verify/"`. |
| `POST` | `/api/tracking/verify/` | **Shared Flow A & Flow B Verification:** Accepts `flow` (`flow_a` or `flow_b`), `mobile_number`, `consent`, and `application_number` (for `flow_b`; `flow_a` reads locked number from session). Calls `ExternalTrackingClient.verify_application()`, enforces 5-attempt lockout, and returns `200` (verified), `404` (`no_match`), `429` (`locked` with `locked_until` ISO timestamp), or `503` (`external_error`, fail-closed). |
| `GET` | `/api/tracking/status/` | Returns session-authenticated external application payload (`401` if unauthenticated or expired). |
| `POST` | `/api/tracking/reset/` | Clears tracking session state and returns `redirect_url: "/"`. |

---

## 5. External Tracking REST API Contract

Configure via environment variables in `.env`:

- `TRACKING_API_BASE_URL` — Base URL of the external tracking server (e.g., `https://tracking.example.com`)
- `TRACKING_API_VERIFY_PATH` — Default `/api/v1/applications/verify/`
- `TRACKING_API_KEY` — Secret API key / bearer token (server-side only)
- `TRACKING_API_AUTH_SCHEME` — Default `Bearer`
- `TRACKING_API_TIMEOUT_SECONDS` — Default `8`

**Expected Request (`POST`):**
```json
{
  "application_number": "UPAY-2026-1001",
  "mobile_number": "9876543210"
}
```

**Expected Response (`200 OK` when matched):**
```json
{
  "matched": true,
  "application": {
    "application_number": "UPAY-2026-1001",
    "status": "Approved",
    "status_label": "Ready for Collection",
    "status_message": "Your application has been approved.",
    "service_name": "Income Certificate",
    "service_description": "Income Certificate application processing",
    "department_office": "Optional",
    "amount": "₹ 250.00",
    "mode_of_payment": "UPI",
    "payment_reference_masked": "UPI-****1234",
    "entry_date": "2026-12-01",
    "expected_completion_date": "2026-12-10",
    "last_updated_at": "05 Dec 2026, 12:00 PM IST"
  }
}
```
Return `404` or `{"matched": false}` when no record matches.

---

## 6. How Phase 2 (Admin Portal) Integrates Without Rebuilding

When building the separate **Admin Portal** in Phase 2:

1. **Reuse `upay_public_db` and the existing `website` / `tracking` models** — do not create a second database or duplicate tables for Services, Categories, Branches, Team, Notices, Offers, Reviews, Gallery, FAQs, Inquiries, or Legal Policies.
2. **Recommended Integration Pattern:**
   - Mount authenticated `/api/admin/...` DRF ViewSets in this Django backend (using Firebase ID token verification middleware/authentication + SQL-backed `Super Admin`, `Admin`, `Staff` roles, audit logs, and protected-delete approval workflows).
   - Point the separate Admin Portal frontend (hosted on its own subdomain) to those `/api/admin/...` endpoints.
   - Any create/update/publish/unpublish action performed by the Admin Portal immediately reflects on the Public Website because both read and write the exact same `upay_public_db` tables.
3. **Public Safety Flags to Preserve in Admin Portal:**
   - Never auto-set `has_consent=True` (`Testimonial`), `has_publish_consent=True` (`TeamMember`), `is_public_approved=True` (`RegistrationCertification`), `is_verified=True` (`CompanyStat`), or `is_approved=True, is_published=True` (`LegalPolicy`) without explicit Admin/Super Admin confirmation.
