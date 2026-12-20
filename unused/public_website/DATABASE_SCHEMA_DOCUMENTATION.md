# UPAY SERVICES — MySQL Database Schema Documentation

**Updated:** 08 December 2026  
**Environment:** Django `6.1.4` + DRF `3.18.3` + `PyMySQL` `1.2.4`

---

## 1. Database Connections & Migration Summary

1. **`default` Connection (`upay_public_db`):**
   - **Engine:** `django.db.backends.mysql` (`127.0.0.1:3306`, `utf8mb4`, `STRICT_TRANS_TABLES`)
   - **Tables:** `38` (`10` Django built-in + `17` `website_*` + `2` `tracking_*` + `9` `admin_api_*`)
   - **Applied Migrations:** `admin: 3`, `admin_api: 1` (`0001_initial`), `auth: 12`, `contenttypes: 2`, `sessions: 1`, `tracking: 1`, `website: 2` (`0001_initial`, `0002_certificaterecord_category_and_more`).
   - `makemigrations --check --dry-run` reports **No changes detected**.
2. **`tracking` Connection (`upayssmk_upay_trackingDB`, Read-Only):**
   - **Engine:** `tracking.readonly_mysql` (subclass of Django MySQL wrapper supporting remote MySQL `5.7.23` for read-only queries).
   - **Privileges:** `SELECT`-only on `applications`.
   - **Router:** `tracking.db_router.ExternalTrackingRouter` (`allow_migrate('tracking', ...) == False`). Never migrated or modified.

---

## 2. `admin_api_*` Tables Added in Phase 2–4

| Table | Purpose | Key Columns |
|---|---|---|
| `admin_api_adminuserprofile` | Authorized Admin Panel users & RBAC | `user_id` (FK `auth_user`), `user_uid` (UK), `user_code` (UK), `email` (UK), `role`, `module_permissions` (JSON), `is_active`, `last_login_at` |
| `admin_api_trusteddevice` | 7-day trusted browser device records | `user_uid`, `device_token_hash` (SHA-256 UK), `device_name`, `browser`, `operating_system`, `last_verified_at`, `expires_at`, `is_active` |
| `admin_api_loginverification` | Single-use 10-min email verification challenges | `user_uid`, `token_hash` (SHA-256 UK), `pending_challenge_id` (UK), `purpose`, `expires_at`, `verified_at`, `is_used`, `challenge_completed`, `attempt_count` |
| `admin_api_loginsession` | Active session audit linked to `django_session` | `user_uid`, `session_identifier`, `device_id` (FK), `ip_address`, `last_activity_at`, `expires_at`, `is_active` |
| `admin_api_adminauditlog` | Immutable authentication & CRUD audit trail | `actor_uid`, `actor_name`, `actor_role`, `action`, `action_type`, `target_module`, `target_ref`, `outcome`, `ip_address`, `created_at` |
| `admin_api_approvalrequest` | Super Admin approval queue for protected deletions | `request_code` (UK), `requested_by_*`, `action_summary`, `target_module`, `target_model`, `target_object_id`, `status`, `reviewed_by_*`, `reviewed_at` |
| `admin_api_permissionchangerequest` | Staff/Admin permission change workflow | `request_code` (UK), `target_user_uid`, `requested_change`, `proposed_permissions`, `status`, `reviewed_by_*` |
| `admin_api_employee` | Super Admin Employee registry | `employee_code` (UK), `full_name`, `designation`, `department`, `joining_date`, `email`, `phone`, `photo`, `status` |
| `admin_api_intern` | Super Admin Intern cohort registry | `intern_code` (UK), `full_name`, `internship_role`, `college_course`, `start_date`, `end_date`, `email`, `phone`, `photo`, `status` |

## 3. Additive Fields on Existing `website_*` Tables (`website.0002`)

- `website_heroslide`: `start_date`, `end_date`
- `website_service`: `service_code`
- `website_teammember`: `department`
- `website_noticeannouncement`: `display_position`
- `website_offerpromotion`: `start_date`, `discount_label`
- `website_testimonial`: `customer_photo`, `customer_photo_url`, `service_name`, `designation`, `review_date`
- `website_inquiry`: `source`, `assigned_staff_uid`, `assigned_staff_name`, `follow_up_date`, `internal_notes`
- `website_certificaterecord`: `category`, `role_or_designation`, `department`, `start_date`, `completion_date`, `remarks`
