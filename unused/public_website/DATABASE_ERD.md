# UPAY SERVICES — Database Entity Relationship Diagram (ERD)

This ERD reflects all **38 tables** in the `default` MySQL database (`upay_public_db`: `10` Django built-in + `17` `website_*` + `2` `tracking_*` + `9` `admin_api_*`) plus the separate read-only `tracking` MySQL connection (`upayssmk_upay_trackingDB.applications`).

```mermaid
erDiagram
    website_servicecategory ||--o{ website_service : "categorizes (1:N)"
    website_servicecategory ||--o{ website_inquiry : "referenced by (1:N, SET_NULL)"

    auth_user ||--o| admin_api_adminuserprofile : "extends (1:1)"
    admin_api_trusteddevice ||--o{ admin_api_loginsession : "authorizes (1:N, SET_NULL)"

    auth_user ||--o{ auth_user_groups : "assigned (1:N)"
    auth_group ||--o{ auth_user_groups : "contains (1:N)"
    auth_user ||--o{ auth_user_user_permissions : "granted (1:N)"
    auth_permission ||--o{ auth_user_user_permissions : "links (1:N)"
    auth_group ||--o{ auth_group_permissions : "has (1:N)"
    auth_permission ||--o{ auth_group_permissions : "assigned to (1:N)"
    django_content_type ||--o{ auth_permission : "defines (1:N)"
    django_content_type ||--o{ django_admin_log : "targets (1:N)"
    auth_user ||--o{ django_admin_log : "recorded by (1:N)"

    admin_api_adminuserprofile {
        bigint id PK
        bigint user_id FK
        varchar user_uid UK
        varchar user_code UK
        varchar email UK
        varchar role
        json module_permissions
        tinyint is_active
    }

    admin_api_trusteddevice {
        bigint id PK
        varchar user_uid
        varchar device_token_hash UK
        varchar device_name
        datetime last_verified_at
        datetime expires_at
        tinyint is_active
    }

    admin_api_loginverification {
        bigint id PK
        varchar user_uid
        varchar token_hash UK
        varchar pending_challenge_id UK
        datetime expires_at
        datetime verified_at
        tinyint is_used
        tinyint challenge_completed
    }

    admin_api_loginsession {
        bigint id PK
        varchar user_uid
        varchar session_identifier
        bigint device_id FK
        datetime expires_at
        tinyint is_active
    }

    admin_api_adminauditlog {
        bigint id PK
        varchar actor_uid
        varchar action
        varchar action_type
        varchar target_module
        varchar outcome
    }

    admin_api_approvalrequest {
        bigint id PK
        varchar request_code UK
        varchar target_model
        varchar target_object_id
        varchar status
    }

    admin_api_permissionchangerequest {
        bigint id PK
        varchar request_code UK
        varchar target_user_uid
        varchar status
    }

    admin_api_employee {
        bigint id PK
        varchar employee_code UK
        varchar full_name
        varchar designation
        varchar status
    }

    admin_api_intern {
        bigint id PK
        varchar intern_code UK
        varchar full_name
        varchar internship_role
        varchar status
    }

    website_servicecategory {
        bigint id PK
        varchar name
        varchar slug UK
        int display_order
        tinyint is_active
    }

    website_service {
        bigint id PK
        bigint category_id FK
        varchar name
        varchar slug UK
        varchar service_code
        tinyint is_featured
        tinyint is_active
    }

    website_inquiry {
        bigint id PK
        varchar reference_id UK
        bigint service_category_id FK
        varchar full_name
        varchar mobile_number
        varchar status
        date follow_up_date
    }

    website_certificaterecord {
        bigint id PK
        varchar certificate_number UK
        varchar category
        varchar status
        tinyint is_public_verifiable
    }

    tracking_trackingattemptstate {
        bigint id PK
        varchar identifier_type
        varchar identifier_hash
        smallint lockout_tier
        datetime locked_until
    }

    tracking_trackingaccesslog {
        bigint id PK
        varchar application_number_masked
        varchar outcome
        varchar flow
    }
```

## Database Boundaries

1. **`default` (`upay_public_db`):** Owned exclusively by `public_website/` Django migrations (`website`, `tracking`, `admin_api`, Django core).
2. **`tracking` (`upayssmk_upay_trackingDB`):** Read-only (`SELECT`-only) external MySQL connection to `applications` via `tracking.readonly_mysql` and `tracking.db_router.ExternalTrackingRouter`. Never migrated or written to by Django.
